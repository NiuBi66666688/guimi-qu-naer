export type User = {
  id: number
  username: string
  email: string
  nickname: string
  age_band: string
  gender: string | null
  city_id: number | null
  city: string | null
  is_seed: boolean
  seed_role: string
  seed_title: string
  has_location: boolean
}

export type Attraction = {
  attraction_id: number
  name: string
  category: string
  tags: string[]
  description?: string
  address?: string
  city_id: number
  city: string | null
  lat: number
  lng: number
  image_url: string
  avg_rating: number
  rating_count: number
  ticket_price: number
  open_hours?: string
  suggested_duration?: string
  suggested_seasons?: number[]
  popularity: number
}

export type ScoreBreakdown = {
  ncf: number | null
  itemcf: number | null
  content: number
  type_match: number
  text_match: number
  popularity: number
  distance: number | null
  season: number
}

export type RecItem = Attraction & {
  score: number
  distance_km: number | null
  scores: ScoreBreakdown
  reason: string
  reason_source: string
  liked_names: string[]
  fallback_note?: string
}

export type RecommendationResponse = {
  algorithm: string
  algorithm_label: string
  location: { lat: number | null; lng: number | null; city_id: number | null }
  fallback_note: string | null
  items: RecItem[]
}

export type Profile = {
  user_id: number
  nickname: string
  age_band: string
  gender: string | null
  city_id: number | null
  city: string | null
  is_seed: boolean
  seed_role: string
  seed_title: string
  preference_vector: Record<string, number>
  explicit_preferences: string[]
  labels: string[]
  stats: { rating_count: number; favorite_count: number; avg_score: number | null; category_counts: Record<string, number>; distinct_categories: number }
  updated_at: string
}

export type SeedAccount = {
  username: string
  role: string
  title: string
  city: string | null
  city_id: number | null
  labels: string[]
  rating_count: number
}

export type HomeStats = { attractions: number; cities: number; users: number; ratings: number; reviews: number }

export type CompareColumn = { algorithm: string; label: string; items: RecItem[] }

export type CompareResponse = {
  dataset?: string
  user: { id: number; nickname: string; labels: string[]; city: string | null; is_seed: boolean }
  columns: CompareColumn[]
}

export type MovieRecItem = {
  movie_id: number
  title: string
  year: number | null
  genres: string[]
  avg_rating: number
  rating_count: number
  score: number
}

export type MovieCompareColumn = { algorithm: string; label: string; items: MovieRecItem[]; fallback_note?: string }

export type MovieCompareResponse = {
  dataset: 'movielens'
  user: { id: number; nickname: string; labels: string[]; city: string | null; is_seed: boolean }
  twin: {
    ml_user_id: number
    age: number | null
    gender: string
    occupation: string
    n_ratings: number
    match: number
    top_genres: string[]
    shared_genres: string[]
  }
  mapped_genres: string[]
  default_genres: string[]
  genre_options: { key: string; label: string }[]
  columns: MovieCompareColumn[]
}

export type MetricsResponse = {
  available: boolean
  note?: string
  dataset?: string
  dataset_label?: string
  dataset_source?: string
  n_users?: number
  n_items?: number
  n_ratings?: number
  ncf_rmse?: number
  ncf_mae?: number
  methods?: string[]
  metrics?: Record<string, Record<string, number>>
  ranking?: Record<string, Record<string, number>>
  cold_start?: Record<string, Record<string, number>>
}

export type CityInfo = { city_id: number; name: string; province: string; lat: number; lng: number; tourism_heat: number; attraction_count: number }

export type HistoryItem = { attraction_id: number; name: string; category: string; city: string | null; avg_rating: number; image_url: string; score?: number; created_at: string }

export type DataInfo = {
  data_mode: string
  rating_sources: Record<string, number>
  real_ratio: number
  simulated_ratio: number
  sources: { name: string; license: string; use: string }[]
  notes: string[]
}
