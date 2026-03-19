<template>
  <div class="module-entry-grid">
    <button class="module-entry-card" type="button" @click="$emit('select')">
      <div class="entry-badge">{{ badge }}</div>
      <h3 class="entry-title">{{ title }}</h3>
      <p class="entry-description">{{ description }}</p>
      <ul class="entry-points">
        <li v-for="point in points" :key="point">{{ point }}</li>
      </ul>
      <div class="entry-action">{{ actionText }}</div>
    </button>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  badge: string
  title: string
  description: string
  points: string[]
  actionText: string
}>()

defineEmits<{
  (e: 'select'): void
}>()
</script>

<style scoped>
.module-entry-grid {
  width: 100%;
}

.module-entry-card {
  width: 100%;
  text-align: left;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: rgba(255, 255, 255, 0.96);
  border-radius: 24px;
  padding: 28px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.05);
  cursor: pointer;
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
}

.module-entry-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.08);
  border-color: rgba(255, 36, 66, 0.18);
}

.entry-badge {
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(255, 36, 66, 0.08);
  color: var(--primary);
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 18px;
}

.entry-title {
  font-size: 28px;
  line-height: 1.3;
  color: var(--text-main);
  margin-bottom: 12px;
}

.entry-description {
  font-size: 15px;
  line-height: 1.7;
  color: var(--text-sub);
  margin-bottom: 18px;
}

.entry-points {
  list-style: none;
  padding: 0;
  margin: 0 0 24px;
  display: grid;
  gap: 10px;
}

.entry-points li {
  position: relative;
  padding-left: 18px;
  color: var(--text-main);
  font-size: 14px;
  line-height: 1.6;
}

.entry-points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 9px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--primary);
}

.entry-action {
  display: inline-flex;
  align-items: center;
  color: var(--primary);
  font-size: 14px;
  font-weight: 600;
}
</style>
