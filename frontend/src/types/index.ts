// 与 backend/app/models/schemas.py 对齐的类型定义（见 docs/redesign/baseline/api-contract.md）

export interface CityStay {
  city: string
  days: number
}

export interface Location {
  longitude: number
  latitude: number
}

export interface Attraction {
  name: string
  address: string
  location: Location
  visit_duration: number
  description: string
  category?: string | null
  rating?: number | null
  photos?: string[]
  poi_id?: string
  image_url?: string | null
  ticket_price: number
  reservation_required?: boolean
  reservation_tips?: string
}

export interface Meal {
  type: string
  name: string
  address?: string | null
  location?: Location | null
  description?: string | null
  estimated_cost: number
}

export interface Hotel {
  name: string
  address: string
  location?: Location | null
  price_range: string
  rating: string
  distance: string
  type: string
  estimated_cost: number
}

export interface Budget {
  total_attractions: number
  total_hotels: number
  total_meals: number
  total_transportation: number
  total_inter_city_transport?: number
  total: number
}

export interface DayPlan {
  date: string
  day_index: number
  city?: string
  is_transfer_day?: boolean
  transfer_info?: string | null
  description: string
  transportation: string
  accommodation: string
  hotel?: Hotel | null
  attractions: Attraction[]
  meals: Meal[]
}

export interface WeatherInfo {
  date: string
  city?: string
  day_weather: string
  night_weather: string
  day_temp: number
  night_temp: number
  wind_direction: string
  wind_power: string
}

export interface TripPlan {
  city: string
  cities?: string[]
  start_date: string
  end_date: string
  days: DayPlan[]
  weather_info: WeatherInfo[]
  overall_suggestions: string
  budget?: Budget | null
}

export interface TripFormData {
  city: string
  cities?: CityStay[]
  start_date: string
  end_date: string
  travel_days: number
  transportation: string
  accommodation: string
  preferences: string[]
  free_text_input: string
  language?: string
  user_id?: string
}

export interface TripPlanResponse {
  success: boolean
  message: string
  plan_id?: string | null
  data?: TripPlan | null
  graph_data?: KnowledgeGraphData | null
}

export interface TripHistoryItem {
  plan_id: string
  task_id: string
  city: string
  cities?: string[]
  start_date: string
  end_date: string
  travel_days: number
  updated_at: string
  overall_suggestions?: string
}

export type TripTaskStatus = 'processing' | 'completed' | 'failed'

export interface TripTaskCreated {
  task_id: string
  plan_id: string
  status: string
  ws_url: string
  message: string
}

export interface TripTaskStatusResponse {
  task_id: string
  plan_id: string
  status: TripTaskStatus
  stage?: string
  progress?: number
  message?: string
  progress_text?: string
  error?: string
  request_payload?: Record<string, unknown>
  result?: TripPlanResponse | null
}

export interface TripPlanUpdateResponse {
  success: boolean
  message: string
  plan_id: string
  updated_at: string
  result?: TripPlanResponse | null
}

export interface TripTaskEvent {
  task_id: string
  plan_id: string
  status: TripTaskStatus
  stage: string
  progress: number
  message: string
  error?: string
  result?: TripPlanResponse
}

// ============ 知识图谱 ============

export interface GraphNode {
  id: string
  name: string
  category: number
  symbolSize: number
  itemStyle?: { color?: string }
  value?: string
}

export interface GraphEdge {
  source: string
  target: string
  label?: string
}

export interface GraphCategory {
  name: string
}

export interface KnowledgeGraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
  categories: GraphCategory[]
}

// ============ 运行时配置（脱敏视图） ============

export interface RuntimeSettingsView {
  has_vite_amap_web_key: boolean
  vite_amap_web_key_hint: string
  has_vite_amap_web_js_key: boolean
  vite_amap_web_js_key_hint: string
  has_google_maps_api_key: boolean
  google_maps_api_key_hint: string
  has_xhs_cookie: boolean
  xhs_cookie_hint: string
  has_openai_api_key: boolean
  openai_api_key_hint: string
  google_maps_proxy: string
  openai_base_url: string
  openai_model: string
}

export interface RuntimeSettingsUpdate {
  vite_amap_web_key?: string
  vite_amap_web_js_key?: string
  google_maps_api_key?: string
  google_maps_proxy?: string
  xhs_cookie?: string
  openai_api_key?: string
  openai_base_url?: string
  openai_model?: string
}

// ============ AI 行程问答 ============

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface TripChatRequest {
  message: string
  trip_plan: Record<string, unknown>
  history: ChatMessage[]
}

export interface TripChatResponse {
  success: boolean
  reply: string
}
