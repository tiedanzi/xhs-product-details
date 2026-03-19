"""图片生成服务"""
import logging
import os
import uuid
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from typing import Dict, Any, Generator, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont
from backend.config import Config
from backend.generators.factory import ImageGeneratorFactory
from backend.utils.image_compressor import compress_image

logger = logging.getLogger(__name__)


class ImageService:
    """图片生成服务类"""

    # 并发配置
    MAX_CONCURRENT = 15  # 最大并发数
    AUTO_RETRY_COUNT = 1  # 不自动重试，超时后让用户手动重试

    def __init__(self, provider_name: str = None, runtime_config: Optional[dict] = None):
        """
        初始化图片生成服务

        Args:
            provider_name: 服务商名称，如果为None则使用配置文件中的激活服务商
        """
        logger.debug("初始化 ImageService...")

        self.runtime_config = runtime_config or {}

        # 获取服务商配置
        if self.runtime_config:
            provider_config = self._get_runtime_provider_config(provider_name)
            provider_name = provider_name or provider_config.get('name') or provider_config.get('type')
        else:
            if provider_name is None:
                provider_name = Config.get_active_image_provider()
            provider_config = Config.get_image_provider_config(provider_name)

        logger.info(f"使用图片服务商: {provider_name}")

        # 创建生成器实例
        provider_type = provider_config.get('type', provider_name)
        logger.debug(f"创建生成器: type={provider_type}")
        self.generator = ImageGeneratorFactory.create(provider_type, provider_config)

        # 保存配置信息
        self.provider_name = provider_name
        self.provider_config = provider_config

        # 检查是否启用短 prompt 模式
        self.use_short_prompt = provider_config.get('short_prompt', False)

        # 加载提示词模板
        self.generic_prompt_template = self._load_prompt_template("image_prompt.txt")
        self.prompt_template_short = self._load_prompt_template("image_prompt_short.txt")
        self.product_prompt_template = self._load_prompt_template("product_image_prompt.txt")

        # 历史记录根目录
        self.history_root_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "history"
        )
        os.makedirs(self.history_root_dir, exist_ok=True)

        # 当前任务的输出目录（每个任务一个子文件夹）
        self.current_task_dir = None

        # 存储任务状态（用于重试）
        self._task_states: Dict[str, Dict] = {}

        logger.info(f"ImageService 初始化完成: provider={provider_name}, type={provider_type}")

    def _get_runtime_provider_config(self, provider_name: Optional[str] = None) -> Dict[str, Any]:
        """从运行时配置中获取图片服务商配置"""
        image_config = self.runtime_config.get('image') or self.runtime_config.get('image_config') or {}
        providers = image_config.get('providers', {})
        active_provider = provider_name or image_config.get('active_provider')

        if not providers:
            logger.error("运行时配置中未找到任何图片服务商")
            raise ValueError(
                "未找到运行时图片服务商配置。\n"
                "解决方案：在前端本地设置中填写图片服务商信息后重试"
            )

        if not active_provider:
            active_provider = next(iter(providers.keys()), None)

        if not active_provider or active_provider not in providers:
            available = ', '.join(providers.keys())
            logger.error(f"运行时图片服务商 [{active_provider}] 不存在，可用: {available}")
            raise ValueError(
                f"未找到运行时图片服务商配置: {active_provider}\n"
                f"可用的服务商: {available}"
            )

        provider_config = dict(providers.get(active_provider, {}))
        provider_config.setdefault('name', active_provider)

        if not provider_config.get('api_key'):
            logger.error(f"运行时图片服务商 [{active_provider}] 未配置 API Key")
            raise ValueError(
                f"图片服务商 {active_provider} 未配置 API Key\n"
                "解决方案：在前端本地设置中填写该服务商的 API Key"
            )

        return provider_config

    def _load_prompt_template(self, filename: str) -> str:
        """加载 Prompt 模板"""
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "prompts",
            filename
        )
        if not os.path.exists(prompt_path):
            # 如果短模板不存在，返回空字符串
            return ""
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()

    def _infer_product_layout_guidance(self, page_content: str, page_type: str) -> str:
        """根据页面内容推断更贴近商品详情页的画面策略。"""
        page_text = page_content or ""
        normalized = page_text.lower()
        guidance: List[str] = []

        if page_type == "cover":
            guidance.extend([
                "优先使用主视觉构图，商品主体占据绝对焦点，适合放大标题和一句核心利益点。",
                "背景保持干净，可以使用浅蓝、白色、浅灰渐变和简洁圆台，像电商主图海报。"
            ])

        if any(keyword in page_text for keyword in ["参数", "尺寸", "信息", "规格", "型号", "重量", "镜框宽", "镜片"]):
            guidance.extend([
                "做成参数信息页风格，优先使用正视图或侧视图，配尺寸辅助线、规格卡和分栏信息。",
                "参数区要整洁留白，不要做成长段说明海报。"
            ])

        if any(keyword in page_text for keyword in ["细节", "鼻托", "镜腿", "铰链", "材质", "工艺", "边框", "镜框", "镜片边缘"]):
            guidance.extend([
                "优先做局部放大特写，用 close-up 镜头强调做工和结构细节。",
                "可以使用箭头、编号、局部标注，但标注数量不要过多，保证高级简洁。"
            ])

        if any(keyword in page_text for keyword in ["轻", "舒适", "佩戴", "轻盈", "无负担", "柔韧", "贴合"]):
            guidance.extend([
                "画面氛围更轻盈，可以结合羽毛、漂浮、弧线或柔和阴影表达轻量与舒适。",
                "仍然要以商品为主体，不要用抽象装饰抢戏。"
            ])

        if any(keyword in normalized for keyword in ["防蓝光", "blue light", "功能", "核心卖点", "卖点", "护眼", "清晰"]):
            guidance.extend([
                "用简洁功能图标或短标签辅助表达功能点，图标只做辅助，不要占据主画面。",
                "功能说明要短句化，避免信息堆满。"
            ])

        if any(keyword in page_text for keyword in ["场景", "适用", "人群", "办公", "阅读", "居家", "通勤"]):
            guidance.extend([
                "如果出现使用场景，只能作为弱场景烘托，商品仍要保持前景主角位置。",
                "避免家庭合照或社媒生活照既视感。"
            ])

        if page_type == "summary":
            guidance.extend([
                "适合做收尾总结页，用 3-4 个精炼卖点和清晰购买理由收束整套详情图。",
                "版式要像商品收尾页，不要做成社媒总结卡片。"
            ])

        if not guidance:
            guidance.extend([
                "采用商品详情页通用版式：大商品主体 + 短标题 + 少量卖点 + 干净背景。",
                "优先表现商品结构、材质和卖点，不要生成社交平台分享感。"
            ])

        return "\n".join(f"- {item}" for item in guidance)

    def _normalize_generation_mode(self, generation_mode: str) -> str:
        """标准化生成模式。"""
        return generation_mode if generation_mode in {"generic", "product"} else "generic"

    def _compress_user_images(self, user_images: Optional[List[bytes]]) -> Optional[List[bytes]]:
        """压缩用户参考图，便于持久化和后续重试复用。"""
        if not user_images:
            return None
        return [compress_image(img, max_size_kb=200) for img in user_images]

    def _requires_product_references(self, pages: List[Dict]) -> bool:
        """判断当前请求是否包含商品详情生成。"""
        return any(
            self._normalize_generation_mode(page.get("generation_mode", "generic")) == "product"
            for page in pages
        )

    def _product_reference_error(self) -> str:
        """商品模式缺少参考图时的统一报错。"""
        return (
            "商品详情模式必须提供商品参考图，才能保证生成结果与上传商品一致。\n"
            "请返回首页重新上传商品主图后再生成或重试。"
        )

    def _build_prompt(
        self,
        page_content: str,
        page_type: str,
        full_outline: str,
        user_topic: str,
        generation_mode: str,
        has_reference_images: bool
    ) -> str:
        """构建页面图片生成 prompt"""
        if generation_mode == 'product':
            reference_requirement = (
                "用户提供了商品参考图。必须尽量保持商品主体一致：包括外观结构、颜色、材质、轮廓、装饰细节、品牌位和核心卖点，不要只参考风格后重新设计一个无关商品。"
                if has_reference_images else
                "当前没有商品参考图，请根据商品信息生成商品详情图画面，不要输出社交媒体风、小红书风、拍立得风或杂志封面风。"
            )
            page_type_label = {
                'cover': '商品主视觉页',
                'content': '商品详情页',
                'summary': '购买引导/总结页'
            }.get(page_type, '商品详情页')
            product_layout_guidance = self._infer_product_layout_guidance(page_content, page_type)
            if self.product_prompt_template:
                return self.product_prompt_template.format(
                    page_type_label=page_type_label,
                    page_content=page_content,
                    user_topic=user_topic if user_topic else "未提供",
                    full_outline=full_outline,
                    reference_requirement=reference_requirement,
                    product_layout_guidance=product_layout_guidance
                )

            return f"""请生成一张适用于商品详情展示的高质量竖版图片，不要生成小红书风、社交媒体拼贴风或带博主分享感的版式。

页面类型：{page_type_label}
页面内容：
{page_content}

商品主题/用户需求：
{user_topic if user_topic else '未提供'}

完整大纲参考：
---
{full_outline}
---

商品参考要求：
{reference_requirement}

当前页面的优先画面策略：
{product_layout_guidance}

关键要求：
1. 画面用途必须是商品详情图，重点突出商品展示、卖点说明、材质细节、功能亮点、使用场景和购买理由，不要做成社媒笔记封面。
2. 商品必须成为视觉主体，构图围绕商品本身，不要生成与参考商品无关的主体元素。
3. 文案排版要像商品详情模块：信息清晰、模块化、重点明确，避免大面积空话和情绪化分享语气。
4. 如果页面需要文字，文字要少而准，突出材质、工艺、功能、适用场景、优势说明、购买理由等信息。
5. 允许使用干净背景、局部放大、功能标注、细节特写、场景演示，但整体要保持专业统一，不要出现社交媒体分享感。
6. 保持系列页面视觉统一，但每页都应服务于商品表达，不要加入无关装饰、logo、水印、用户 ID、手机边框或白边。
7. 输出高清竖版图片，不能模糊、不能拉伸、不能旋转倒置。

请直接输出图片。"""

        if self.use_short_prompt and self.prompt_template_short:
            return self.prompt_template_short.format(
                page_content=page_content,
                page_type=page_type
            )

        return self.generic_prompt_template.format(
            page_content=page_content,
            page_type=page_type,
            full_outline=full_outline,
            user_topic=user_topic if user_topic else "未提供"
        )

    def _measure_text_block(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.ImageFont,
        max_width: int,
        line_spacing: int
    ) -> Tuple[List[str], int]:
        """按宽度拆分文本并返回总高度"""
        if not text:
            bbox = draw.textbbox((0, 0), "示例", font=font)
            return [], bbox[3] - bbox[1]

        lines: List[str] = []
        paragraphs = text.split('\n')
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                lines.append("")
                continue

            current = ""
            for char in paragraph:
                candidate = f"{current}{char}"
                bbox = draw.textbbox((0, 0), candidate, font=font)
                if bbox[2] - bbox[0] <= max_width or not current:
                    current = candidate
                else:
                    lines.append(current)
                    current = char
            if current:
                lines.append(current)

        sample_bbox = draw.textbbox((0, 0), "示例文本", font=font)
        line_height = sample_bbox[3] - sample_bbox[1]
        total_height = max(line_height, len(lines) * line_height + max(0, len(lines) - 1) * line_spacing)
        return lines, total_height

    def _draw_text_block(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.ImageFont,
        fill: str,
        box: Tuple[int, int, int, int],
        line_spacing: int = 8
    ) -> None:
        """在指定区域内绘制自动换行文本"""
        x, y, width, _ = box
        lines, _ = self._measure_text_block(draw, text, font, width, line_spacing)
        sample_bbox = draw.textbbox((0, 0), "示例文本", font=font)
        line_height = sample_bbox[3] - sample_bbox[1]

        current_y = y
        for line in lines:
            if line:
                draw.text((x, current_y), line, font=font, fill=fill)
            current_y += line_height + line_spacing

    def _save_image(self, image_data: bytes, filename: str, task_dir: str = None) -> str:
        """
        保存图片到本地，同时生成缩略图

        Args:
            image_data: 图片二进制数据
            filename: 文件名
            task_dir: 任务目录（如果为None则使用当前任务目录）

        Returns:
            保存的文件路径
        """
        if task_dir is None:
            task_dir = self.current_task_dir

        if task_dir is None:
            raise ValueError("任务目录未设置")

        # 保存原图
        filepath = os.path.join(task_dir, filename)
        with open(filepath, "wb") as f:
            f.write(image_data)

        # 生成缩略图（50KB左右）
        thumbnail_data = compress_image(image_data, max_size_kb=50)
        thumbnail_filename = f"thumb_{filename}"
        thumbnail_path = os.path.join(task_dir, thumbnail_filename)
        with open(thumbnail_path, "wb") as f:
            f.write(thumbnail_data)

        return filepath

    def _generate_single_image(
        self,
        page: Dict,
        task_id: str,
        reference_image: Optional[bytes] = None,
        retry_count: int = 0,
        full_outline: str = "",
        user_images: Optional[List[bytes]] = None,
        user_topic: str = ""
    ) -> Tuple[int, bool, Optional[str], Optional[str]]:
        """
        生成单张图片（带自动重试）

        Args:
            page: 页面数据
            task_id: 任务ID
            reference_image: 参考图片（封面图）
            retry_count: 当前重试次数
            full_outline: 完整的大纲文本
            user_images: 用户上传的参考图片列表
            user_topic: 用户原始输入

        Returns:
            (index, success, filename, error_message)
        """
        index = page["index"]
        page_type = page["type"]
        page_content = page["content"]
        generation_mode = page.get("generation_mode", "generic")

        try:
            logger.debug(f"生成图片 [{index}]: type={page_type}")

            prompt = self._build_prompt(
                page_content=page_content,
                page_type=page_type,
                full_outline=full_outline,
                user_topic=user_topic,
                generation_mode=generation_mode,
                has_reference_images=bool(user_images or reference_image)
            )

            # 调用生成器生成图片
            if self.provider_config.get('type') == 'google_genai':
                logger.debug(f"  使用 Google GenAI 生成器")
                reference_images = []
                if user_images:
                    reference_images.extend(user_images)
                elif reference_image:
                    reference_images.append(reference_image)

                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                    temperature=self.provider_config.get('temperature', 1.0),
                    model=self.provider_config.get('model', 'gemini-3-pro-image-preview'),
                    reference_image=reference_image,
                    reference_images=reference_images if reference_images else None,
                )
            elif self.provider_config.get('type') == 'image_api':
                logger.debug(f"  使用 Image API 生成器")
                # Image API 支持多张参考图片
                # 组合参考图片：用户上传的图片 + 封面图
                reference_images = []
                if user_images:
                    reference_images.extend(user_images)
                if reference_image:
                    reference_images.append(reference_image)

                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                    temperature=self.provider_config.get('temperature', 1.0),
                    model=self.provider_config.get('model', 'nano-banana-2'),
                    reference_images=reference_images if reference_images else None,
                )
            else:
                logger.debug(f"  使用 OpenAI 兼容生成器")
                image_data = self.generator.generate_image(
                    prompt=prompt,
                    size=self.provider_config.get('default_size', '1024x1024'),
                    model=self.provider_config.get('model'),
                    quality=self.provider_config.get('quality', 'standard'),
                )

            # 保存图片（使用当前任务目录）
            filename = f"{index}.png"
            self._save_image(image_data, filename, self.current_task_dir)
            logger.info(f"✅ 图片 [{index}] 生成成功: {filename}")

            return (index, True, filename, None)

        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ 图片 [{index}] 生成失败: {error_msg[:200]}")
            return (index, False, None, error_msg)

    def generate_images(
        self,
        pages: list,
        task_id: str = None,
        full_outline: str = "",
        user_images: Optional[List[bytes]] = None,
        user_topic: str = ""
    ) -> Generator[Dict[str, Any], None, None]:
        """
        生成图片（生成器，支持 SSE 流式返回）
        优化版本：先生成封面，然后并发生成其他页面

        Args:
            pages: 页面列表
            task_id: 任务 ID（可选）
            full_outline: 完整的大纲文本（用于保持风格一致）
            user_images: 用户上传的参考图片列表（可选）
            user_topic: 用户原始输入（用于保持意图一致）

        Yields:
            进度事件字典
        """
        if task_id is None:
            task_id = f"task_{uuid.uuid4().hex[:8]}"

        logger.info(f"开始图片生成任务: task_id={task_id}, pages={len(pages)}")

        # 创建任务专属目录
        self.current_task_dir = os.path.join(self.history_root_dir, task_id)
        os.makedirs(self.current_task_dir, exist_ok=True)
        logger.debug(f"任务目录: {self.current_task_dir}")

        normalized_pages = []
        generation_modes = set()
        for page in pages:
            normalized_page = dict(page)
            normalized_generation_mode = normalized_page.get("generation_mode", "generic")
            if normalized_generation_mode not in {"generic", "product"}:
                normalized_generation_mode = "generic"
            normalized_page["generation_mode"] = normalized_generation_mode
            generation_modes.add(normalized_generation_mode)
            normalized_pages.append(normalized_page)
        pages = normalized_pages

        total = len(pages)
        generated_images = []
        failed_pages = []
        cover_image_data = None

        # 压缩用户上传的参考图到200KB以内（减少内存和传输开销）
        compressed_user_images = self._compress_user_images(user_images)

        if self._requires_product_references(pages) and not compressed_user_images:
            raise ValueError(self._product_reference_error())

        # 初始化任务状态
        self._task_states[task_id] = {
            "pages": pages,
            "generated": {},
            "failed": {},
            "cover_image": None,
            "full_outline": full_outline,
            "user_images": compressed_user_images,
            "user_topic": user_topic,
            "generation_mode": next(iter(generation_modes)) if len(generation_modes) == 1 else "mixed"
        }

        # ==================== 第一阶段：生成封面 ====================
        cover_page = None
        other_pages = []

        for page in pages:
            if page["type"] == "cover":
                cover_page = page
            else:
                other_pages.append(page)

        # 如果没有封面，使用第一页作为封面
        if cover_page is None and len(pages) > 0:
            cover_page = pages[0]
            other_pages = pages[1:]

        if cover_page:
            # 发送封面生成进度
            yield {
                "event": "progress",
                "data": {
                    "index": cover_page["index"],
                    "status": "generating",
                    "message": "正在生成封面...",
                    "current": 1,
                    "total": total,
                    "phase": "cover"
                }
            }

            # 生成封面（使用用户上传的图片作为参考）
            index, success, filename, error = self._generate_single_image(
                cover_page, task_id, reference_image=None, full_outline=full_outline,
                user_images=compressed_user_images, user_topic=user_topic
            )

            if success:
                generated_images.append(filename)
                self._task_states[task_id]["generated"][index] = filename

                # 读取封面图片作为参考，并立即压缩到200KB以内
                cover_path = os.path.join(self.current_task_dir, filename)
                with open(cover_path, "rb") as f:
                    cover_image_data = f.read()

                # 压缩封面图（减少内存占用和后续传输开销）
                cover_image_data = compress_image(cover_image_data, max_size_kb=200)
                self._task_states[task_id]["cover_image"] = cover_image_data

                yield {
                    "event": "complete",
                    "data": {
                        "index": index,
                        "status": "done",
                        "image_url": f"/api/images/{task_id}/{filename}",
                        "phase": "cover"
                    }
                }
            else:
                failed_pages.append(cover_page)
                self._task_states[task_id]["failed"][index] = error

                yield {
                    "event": "error",
                    "data": {
                        "index": index,
                        "status": "error",
                        "message": error,
                        "retryable": True,
                        "phase": "cover"
                    }
                }

        # ==================== 第二阶段：生成其他页面 ====================
        if other_pages:
            # 检查是否启用高并发模式
            high_concurrency = self.provider_config.get('high_concurrency', False)

            if high_concurrency:
                # 高并发模式：并行生成
                yield {
                    "event": "progress",
                    "data": {
                        "status": "batch_start",
                        "message": f"开始并发生成 {len(other_pages)} 页内容...",
                        "current": len(generated_images),
                        "total": total,
                        "phase": "content"
                    }
                }

                # 使用线程池并发生成
                with ThreadPoolExecutor(max_workers=self.MAX_CONCURRENT) as executor:
                    # 提交所有任务
                    future_to_page = {
                        executor.submit(
                            self._generate_single_image,
                            page,
                            task_id,
                            cover_image_data,  # 使用封面作为参考
                            0,  # retry_count
                            full_outline,  # 传入完整大纲
                            compressed_user_images,  # 用户上传的参考图片（已压缩）
                            user_topic  # 用户原始输入
                        ): page
                        for page in other_pages
                    }

                    # 发送每个页面的进度
                    for page in other_pages:
                        yield {
                            "event": "progress",
                            "data": {
                                "index": page["index"],
                                "status": "generating",
                                "current": len(generated_images) + 1,
                                "total": total,
                                "phase": "content"
                            }
                        }

                    # 收集结果
                    for future in as_completed(future_to_page):
                        page = future_to_page[future]
                        try:
                            index, success, filename, error = future.result()

                            if success:
                                generated_images.append(filename)
                                self._task_states[task_id]["generated"][index] = filename

                                yield {
                                    "event": "complete",
                                    "data": {
                                        "index": index,
                                        "status": "done",
                                        "image_url": f"/api/images/{task_id}/{filename}",
                                        "phase": "content"
                                    }
                                }
                            else:
                                failed_pages.append(page)
                                self._task_states[task_id]["failed"][index] = error

                                yield {
                                    "event": "error",
                                    "data": {
                                        "index": index,
                                        "status": "error",
                                        "message": error,
                                        "retryable": True,
                                        "phase": "content"
                                    }
                                }

                        except Exception as e:
                            failed_pages.append(page)
                            error_msg = str(e)
                            self._task_states[task_id]["failed"][page["index"]] = error_msg

                            yield {
                                "event": "error",
                                "data": {
                                    "index": page["index"],
                                    "status": "error",
                                    "message": error_msg,
                                    "retryable": True,
                                    "phase": "content"
                                }
                            }
            else:
                # 顺序模式：逐个生成
                yield {
                    "event": "progress",
                    "data": {
                        "status": "batch_start",
                        "message": f"开始顺序生成 {len(other_pages)} 页内容...",
                        "current": len(generated_images),
                        "total": total,
                        "phase": "content"
                    }
                }

                for page in other_pages:
                    # 发送生成进度
                    yield {
                        "event": "progress",
                        "data": {
                            "index": page["index"],
                            "status": "generating",
                            "current": len(generated_images) + 1,
                            "total": total,
                            "phase": "content"
                        }
                    }

                    # 生成单张图片
                    index, success, filename, error = self._generate_single_image(
                        page,
                        task_id,
                        cover_image_data,
                        0,
                        full_outline,
                        compressed_user_images,
                        user_topic
                    )

                    if success:
                        generated_images.append(filename)
                        self._task_states[task_id]["generated"][index] = filename

                        yield {
                            "event": "complete",
                            "data": {
                                "index": index,
                                "status": "done",
                                "image_url": f"/api/images/{task_id}/{filename}",
                                "phase": "content"
                            }
                        }
                    else:
                        failed_pages.append(page)
                        self._task_states[task_id]["failed"][index] = error

                        yield {
                            "event": "error",
                            "data": {
                                "index": index,
                                "status": "error",
                                "message": error,
                                "retryable": True,
                                "phase": "content"
                            }
                        }

        # ==================== 完成 ====================
        yield {
            "event": "finish",
            "data": {
                "success": len(failed_pages) == 0,
                "task_id": task_id,
                "images": generated_images,
                "total": total,
                "completed": len(generated_images),
                "failed": len(failed_pages),
                "failed_indices": [p["index"] for p in failed_pages]
            }
        }

    def retry_single_image(
        self,
        task_id: str,
        page: Dict,
        use_reference: bool = True,
        full_outline: str = "",
        user_topic: str = "",
        user_images: Optional[List[bytes]] = None
    ) -> Dict[str, Any]:
        """
        重试生成单张图片

        Args:
            task_id: 任务ID
            page: 页面数据
            use_reference: 是否使用封面作为参考
            full_outline: 完整大纲文本（从前端传入）
            user_topic: 用户原始输入（从前端传入）
            user_images: 用户上传的商品参考图（从前端传入）

        Returns:
            生成结果
        """
        self.current_task_dir = os.path.join(self.history_root_dir, task_id)
        os.makedirs(self.current_task_dir, exist_ok=True)

        normalized_page = dict(page)
        normalized_page["generation_mode"] = self._normalize_generation_mode(
            normalized_page.get("generation_mode", "generic")
        )

        reference_image = None
        compressed_user_images = self._compress_user_images(user_images)

        # 首先尝试从任务状态中获取上下文
        if task_id in self._task_states:
            task_state = self._task_states[task_id]
            if use_reference:
                reference_image = task_state.get("cover_image")
            # 如果没有传入上下文，则使用任务状态中的
            if not full_outline:
                full_outline = task_state.get("full_outline", "")
            if not user_topic:
                user_topic = task_state.get("user_topic", "")
            if compressed_user_images is None:
                compressed_user_images = task_state.get("user_images")
        else:
            self._task_states[task_id] = {
                "pages": [normalized_page],
                "generated": {},
                "failed": {},
                "cover_image": None,
                "full_outline": full_outline,
                "user_images": None,
                "user_topic": user_topic,
                "generation_mode": normalized_page["generation_mode"]
            }

        task_state = self._task_states[task_id]
        task_state["pages"] = task_state.get("pages") or [normalized_page]
        task_state["full_outline"] = full_outline
        task_state["user_topic"] = user_topic
        task_state["generation_mode"] = normalized_page["generation_mode"]

        if compressed_user_images is not None:
            task_state["user_images"] = compressed_user_images

        if normalized_page["generation_mode"] == "product" and not task_state.get("user_images"):
            return {
                "success": False,
                "index": normalized_page["index"],
                "error": self._product_reference_error(),
                "retryable": False
            }

        # 如果任务状态中没有封面图，尝试从文件系统加载
        if use_reference and reference_image is None:
            cover_path = os.path.join(self.current_task_dir, "0.png")
            if os.path.exists(cover_path):
                with open(cover_path, "rb") as f:
                    cover_data = f.read()
                # 压缩封面图到 200KB
                reference_image = compress_image(cover_data, max_size_kb=200)
                task_state["cover_image"] = reference_image

        index, success, filename, error = self._generate_single_image(
            normalized_page,
            task_id,
            reference_image,
            0,
            full_outline,
            task_state.get("user_images"),
            user_topic
        )

        if success:
            if task_id in self._task_states:
                self._task_states[task_id]["generated"][index] = filename
                if index in self._task_states[task_id]["failed"]:
                    del self._task_states[task_id]["failed"][index]

            return {
                "success": True,
                "index": index,
                "image_url": f"/api/images/{task_id}/{filename}"
            }
        else:
            return {
                "success": False,
                "index": index,
                "error": error,
                "retryable": True
            }

    def retry_failed_images(
        self,
        task_id: str,
        pages: List[Dict],
        user_images: Optional[List[bytes]] = None
    ) -> Generator[Dict[str, Any], None, None]:
        """
        批量重试失败的图片

        Args:
            task_id: 任务ID
            pages: 需要重试的页面列表
            user_images: 用户上传的商品参考图（从前端传入）

        Yields:
            进度事件
        """
        self.current_task_dir = os.path.join(self.history_root_dir, task_id)
        os.makedirs(self.current_task_dir, exist_ok=True)

        normalized_pages = []
        generation_modes = set()
        for page in pages:
            normalized_page = dict(page)
            normalized_mode = self._normalize_generation_mode(
                normalized_page.get("generation_mode", "generic")
            )
            normalized_page["generation_mode"] = normalized_mode
            generation_modes.add(normalized_mode)
            normalized_pages.append(normalized_page)
        pages = normalized_pages

        # 获取参考图
        reference_image = None
        task_state = self._task_states.get(task_id, {})
        compressed_user_images = self._compress_user_images(user_images)
        if task_state:
            reference_image = task_state.get("cover_image")
            if compressed_user_images is None:
                compressed_user_images = task_state.get("user_images")
            generation_mode = self._normalize_generation_mode(task_state.get("generation_mode", "generic"))
            pages = [
                {
                    **page,
                    "generation_mode": page.get("generation_mode", generation_mode)
                }
                for page in pages
            ]
        else:
            self._task_states[task_id] = {
                "pages": pages,
                "generated": {},
                "failed": {},
                "cover_image": None,
                "full_outline": "",
                "user_images": None,
                "user_topic": "",
                "generation_mode": next(iter(generation_modes)) if len(generation_modes) == 1 else "mixed"
            }
            task_state = self._task_states[task_id]

        if reference_image is None:
            cover_path = os.path.join(self.current_task_dir, "0.png")
            if os.path.exists(cover_path):
                with open(cover_path, "rb") as f:
                    cover_data = f.read()
                reference_image = compress_image(cover_data, max_size_kb=200)
                task_state["cover_image"] = reference_image

        if compressed_user_images is not None:
            task_state["user_images"] = compressed_user_images

        if self._requires_product_references(pages) and not task_state.get("user_images"):
            error_message = self._product_reference_error()
            yield {
                "event": "retry_start",
                "data": {
                    "total": len(pages),
                    "message": f"开始重试 {len(pages)} 张失败的图片"
                }
            }
            for page in pages:
                yield {
                    "event": "error",
                    "data": {
                        "index": page["index"],
                        "status": "error",
                        "message": error_message,
                        "retryable": False
                    }
                }
            yield {
                "event": "retry_finish",
                "data": {
                    "success": False,
                    "total": len(pages),
                    "completed": 0,
                    "failed": len(pages)
                }
            }
            return

        total = len(pages)
        success_count = 0
        failed_count = 0

        yield {
            "event": "retry_start",
            "data": {
                "total": total,
                "message": f"开始重试 {total} 张失败的图片"
            }
        }

        # 并发重试
        # 从任务状态中获取完整大纲
        full_outline = ""
        user_topic = ""
        if task_id in self._task_states:
            full_outline = self._task_states[task_id].get("full_outline", "")
            user_topic = self._task_states[task_id].get("user_topic", "")

        with ThreadPoolExecutor(max_workers=self.MAX_CONCURRENT) as executor:
            future_to_page = {
                executor.submit(
                    self._generate_single_image,
                    page,
                    task_id,
                    reference_image,
                    0,  # retry_count
                    full_outline,  # 传入完整大纲
                    task_state.get("user_images"),
                    user_topic
                ): page
                for page in pages
            }

            for future in as_completed(future_to_page):
                page = future_to_page[future]
                try:
                    index, success, filename, error = future.result()

                    if success:
                        success_count += 1
                        if task_id in self._task_states:
                            self._task_states[task_id]["generated"][index] = filename
                            if index in self._task_states[task_id]["failed"]:
                                del self._task_states[task_id]["failed"][index]

                        yield {
                            "event": "complete",
                            "data": {
                                "index": index,
                                "status": "done",
                                "image_url": f"/api/images/{task_id}/{filename}"
                            }
                        }
                    else:
                        failed_count += 1
                        yield {
                            "event": "error",
                            "data": {
                                "index": index,
                                "status": "error",
                                "message": error,
                                "retryable": True
                            }
                        }

                except Exception as e:
                    failed_count += 1
                    yield {
                        "event": "error",
                        "data": {
                            "index": page["index"],
                            "status": "error",
                            "message": str(e),
                            "retryable": True
                        }
                    }

        yield {
            "event": "retry_finish",
            "data": {
                "success": failed_count == 0,
                "total": total,
                "completed": success_count,
                "failed": failed_count
            }
        }

    def regenerate_image(
        self,
        task_id: str,
        page: Dict,
        use_reference: bool = True,
        full_outline: str = "",
        user_topic: str = "",
        user_images: Optional[List[bytes]] = None
    ) -> Dict[str, Any]:
        """
        重新生成图片（用户手动触发，即使成功的也可以重新生成）

        Args:
            task_id: 任务ID
            page: 页面数据
            use_reference: 是否使用封面作为参考
            full_outline: 完整大纲文本
            user_topic: 用户原始输入
            user_images: 用户上传的商品参考图

        Returns:
            生成结果
        """
        return self.retry_single_image(
            task_id, page, use_reference,
            full_outline=full_outline,
            user_topic=user_topic,
            user_images=user_images
        )

    def get_image_path(self, task_id: str, filename: str) -> str:
        """
        获取图片完整路径

        Args:
            task_id: 任务ID
            filename: 文件名

        Returns:
            完整路径
        """
        task_dir = os.path.join(self.history_root_dir, task_id)
        return os.path.join(task_dir, filename)

    def get_task_state(self, task_id: str) -> Optional[Dict]:
        """获取任务状态"""
        return self._task_states.get(task_id)

    def cleanup_task(self, task_id: str):
        """清理任务状态（释放内存）"""
        if task_id in self._task_states:
            del self._task_states[task_id]


# 全局服务实例
_service_instance = None

def get_image_service(runtime_config: Optional[dict] = None) -> ImageService:
    """获取图片生成服务实例"""
    global _service_instance
    if runtime_config:
        return ImageService(runtime_config=runtime_config)
    if _service_instance is None:
        _service_instance = ImageService()
    return _service_instance

def reset_image_service():
    """重置全局服务实例（配置更新后调用）"""
    global _service_instance
    _service_instance = None
