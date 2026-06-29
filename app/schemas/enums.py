from enum import Enum


class ContentType(str, Enum):
    WEBSITE_HERO = "website_hero"
    LANDING_PAGE = "landing_page"
    PRODUCT_PAGE = "product_page"
    EMAIL = "email"
    AD_COPY = "ad_copy"
    PROPOSAL = "proposal"
    BLOG_INTRO = "blog_intro"
    SOCIAL_POST = "social_post"


class Framework(str, Enum):
    PAS = "pas"          # Problem → Agitate → Solution
    AIDA = "aida"        # Attention → Interest → Desire → Action
    BAB = "bab"          # Before → After → Bridge
    FAB = "fab"          # Features → Advantages → Benefits
    FOUR_PS = "four_ps"  # Promise → Picture → Proof → Push
    PASTOR = "pastor"    # Problem → Amplify → Story → Transformation → Offer → Response
    NONE = "none"        # Free-form; no specific framework


class Tone(str, Enum):
    PROFESSIONAL = "professional"
    CONVERSATIONAL = "conversational"
    BOLD = "bold"
    LUXURY = "luxury"
    PLAYFUL = "playful"
    TECHNICAL = "technical"
    EMPATHETIC = "empathetic"
