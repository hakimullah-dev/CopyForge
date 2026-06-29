export type ContentType =
  | 'website_hero'
  | 'landing_page'
  | 'product_page'
  | 'email'
  | 'ad_copy'
  | 'proposal'
  | 'blog_intro'
  | 'social_post'

export type Tone =
  | 'professional'
  | 'conversational'
  | 'bold'
  | 'luxury'
  | 'playful'
  | 'technical'
  | 'empathetic'

export type Framework =
  | 'pas'
  | 'aida'
  | 'bab'
  | 'fab'
  | 'four_ps'
  | 'pastor'
  | 'none'

export interface CopyRequest {
  raw_user_input: string
  content_type: ContentType
  tone?: Tone
  brand_voice_id?: string
}

export interface CopyBrief {
  product_name: string
  product_description: string
  target_audience: string
  primary_goal: string
  key_benefits: string[]
  unique_selling_points: string[]
  content_type: ContentType
  tone: Tone
  is_complete: boolean
  missing_fields: string[]
  word_count_target?: number | null
  extra_notes?: string | null
  competitors?: string[]
}

export interface SectionPlanItem {
  section: string
  intent: string
  key_message: string
}

export interface CopyBlueprint {
  chosen_framework: Framework
  rationale: string
  big_idea: string
  emotional_angle: string
  target_objection_to_crush: string
  section_plan: SectionPlanItem[]
  cta_strategy: string
}

export interface DimensionScore {
  score: number
  reason: string
}

export interface EvalScore {
  clarity: DimensionScore
  specificity: DimensionScore
  persuasion: DimensionScore
  voice_match: DimensionScore
  hook_strength: DimensionScore
  cta_strength: DimensionScore
  human_feel: DimensionScore
  overall: number
  notes: string
  banned_word_count: number
  reading_grade: number
  avg_sentence_length: number
  word_count: number
  word_count_delta?: number | null
}

export interface CopyDraft {
  content: string
  framework_used: Framework
  section_breakdown: Record<string, string>
  version: number
  variants: string[]
}

export interface CopyOutput {
  final_content: string
  brief: CopyBrief
  blueprint: CopyBlueprint
  eval_score: EvalScore | null
  versions: CopyDraft[]
}

export interface IncompleteBriefDetail {
  type: 'incomplete_brief'
  questions: string[]
}

export interface VoiceSummary {
  id: string
  name: string
  created_at: string
}

// Human-readable labels
export const CONTENT_TYPE_LABELS: Record<ContentType, string> = {
  website_hero: 'Website Hero',
  landing_page: 'Landing Page',
  product_page: 'Product Page',
  email: 'Email',
  ad_copy: 'Ad Copy',
  proposal: 'Proposal',
  blog_intro: 'Blog Intro',
  social_post: 'Social Post',
}

export const TONE_LABELS: Record<Tone, string> = {
  professional: 'Professional',
  conversational: 'Conversational',
  bold: 'Bold',
  luxury: 'Luxury',
  playful: 'Playful',
  technical: 'Technical',
  empathetic: 'Empathetic',
}

export const FRAMEWORK_LABELS: Record<Framework, string> = {
  pas: 'PAS — Problem → Agitate → Solution',
  aida: 'AIDA — Attention → Interest → Desire → Action',
  bab: 'BAB — Before → After → Bridge',
  fab: 'FAB — Features → Advantages → Benefits',
  four_ps: '4Ps — Promise → Picture → Proof → Push',
  pastor: 'PASTOR — Problem → Amplify → Story → Transformation → Offer → Response',
  none: 'Free-form',
}
