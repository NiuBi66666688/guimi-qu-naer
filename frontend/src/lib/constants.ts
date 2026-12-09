export const CATEGORIES = ['自然风光', '历史古迹', '古镇古村', '宗教文化', '博物馆与展馆', '主题乐园', '城市地标', '休闲公园', '民俗体验', '红色旅游']

export const ALGORITHMS = [
  { key: 'hybrid', label: '混合重排', hint: '距离、类型、协同一起算' },
  { key: 'ncf', label: 'NCF', hint: '神经协同过滤，越用越懂你' },
  { key: 'content', label: '基于内容', hint: '冷启动也能推，理由清楚' },
  { key: 'itemcf', label: 'ItemCF', hint: '喜欢 A 的人也喜欢 B' },
  { key: 'popular', label: '热门榜', hint: '不个性化时的样子' },
] as const

export const CATEGORY_EMOJI: Record<string, string> = {
  自然风光: '⛰️',
  历史古迹: '🏯',
  古镇古村: '🏮',
  宗教文化: '🛕',
  博物馆与展馆: '🏛️',
  主题乐园: '🎠',
  城市地标: '🌆',
  休闲公园: '🌳',
  民俗体验: '🎭',
  红色旅游: '⭐',
}

export const CATEGORY_GRADIENT: Record<string, string> = {
  自然风光: 'from-emerald-200 to-teal-400',
  历史古迹: 'from-amber-200 to-orange-400',
  古镇古村: 'from-rose-200 to-red-400',
  宗教文化: 'from-yellow-200 to-amber-400',
  博物馆与展馆: 'from-sky-200 to-blue-400',
  主题乐园: 'from-fuchsia-200 to-pink-400',
  城市地标: 'from-violet-200 to-purple-400',
  休闲公园: 'from-lime-200 to-green-400',
  民俗体验: 'from-orange-200 to-rose-400',
  红色旅游: 'from-red-200 to-red-500',
}

export const AUTHOR = {
  github: 'https://github.com/NiuBi66666688',
  email: '227110038@qq.com',
}
