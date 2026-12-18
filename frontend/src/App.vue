<template>
  <a-config-provider :theme="themeConfig" :locale="antdLocale">
    <router-view />
  </a-config-provider>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { theme } from 'ant-design-vue'
import dayjs from 'dayjs'
import 'dayjs/locale/zh-cn'
import 'dayjs/locale/ja'
import 'dayjs/locale/en'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import jaJP from 'ant-design-vue/es/locale/ja_JP'
import enUS from 'ant-design-vue/es/locale/en_US'
import { setAppLocale, type AppLocale } from '@/i18n'

const { t, locale } = useI18n()

const themeConfig = {
  algorithm: theme.darkAlgorithm,
  token: {
    colorPrimary: '#ff8a3d',
    colorInfo: '#ff8a3d',
    colorSuccess: '#5cc8ae',
    colorWarning: '#ffb25e',
    colorError: '#f0705c',
    colorBgBase: '#0b1117',
    colorBgContainer: '#111a23',
    colorBgElevated: '#16222e',
    colorBgMask: 'rgba(4, 8, 12, 0.6)',
    colorBorder: 'rgba(233, 226, 208, 0.18)',
    colorBorderSecondary: 'rgba(233, 226, 208, 0.10)',
    colorText: '#f2ecde',
    colorTextSecondary: '#b6b3a4',
    colorTextTertiary: '#79838d',
    colorTextQuaternary: '#5b666f',
    colorFillSecondary: 'rgba(255, 255, 255, 0.06)',
    colorFillTertiary: 'rgba(255, 255, 255, 0.04)',
    borderRadius: 10,
    controlHeight: 38,
    fontFamily: "'Outfit', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif",
    fontSize: 14,
  },
  components: {
    Button: {
      primaryColor: '#1b1208',
      defaultBg: 'rgba(255, 255, 255, 0.02)',
      defaultBorderColor: 'rgba(233, 226, 208, 0.18)',
      defaultColor: '#f2ecde',
    },
    Input: {
      activeBorderColor: '#ff8a3d',
      hoverBorderColor: 'rgba(233, 226, 208, 0.28)',
      activeShadow: '0 0 0 3px rgba(255, 138, 61, 0.16)',
    },
    Select: {
      selectorBg: 'rgba(0, 0, 0, 0.22)',
      optionSelectedBg: 'rgba(255, 138, 61, 0.11)',
      optionSelectedColor: '#ffb25e',
      optionActiveBg: 'rgba(255, 255, 255, 0.05)',
    },
    DatePicker: {
      activeBorderColor: '#ff8a3d',
      hoverBorderColor: 'rgba(233, 226, 208, 0.28)',
      activeShadow: '0 0 0 3px rgba(255, 138, 61, 0.16)',
      cellActiveWithRangeBg: 'rgba(255, 138, 61, 0.2)',
    },
    Modal: {
      contentBg: '#111a23',
      headerBg: 'transparent',
      titleColor: '#f2ecde',
      titleFontSize: 19,
    },
  },
}

const antdLocale = computed(() => {
  if (locale.value === 'zh-CN') return zhCN
  if (locale.value === 'ja-JP') return jaJP
  return enUS
})

watch(
  locale,
  (nextLocale) => {
    const next = nextLocale as AppLocale
    setAppLocale(next)
    dayjs.locale(next === 'zh-CN' ? 'zh-cn' : next === 'ja-JP' ? 'ja' : 'en')
    document.title = t('app.title')
  },
  { immediate: true }
)
</script>
