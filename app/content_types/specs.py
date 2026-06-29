"""
Content-type specification registry.

Each ContentType maps to a ContentSpec that carries the structural rules,
length guidance, required section order, output format, and any type-specific
LLM instructions that the Strategist and Writer agents need.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.schemas.enums import ContentType


@dataclass(frozen=True)
class ContentSpec:
    content_type: ContentType
    typical_sections: tuple[str, ...]
    length_guidance: str
    structural_rules: tuple[str, ...]
    output_format: Literal["markdown", "sectioned_json", "plain"]
    type_specific_instructions: str
    # Section labels whose text gets extracted into CopyDraft.variants.
    # Empty for content types that don't need variants.
    variant_sections: tuple[str, ...] = field(default=())


def get_spec(content_type: ContentType) -> ContentSpec:
    """Return the ContentSpec for the given ContentType."""
    return _REGISTRY[content_type]


_REGISTRY: dict[ContentType, ContentSpec] = {
    ContentType.WEBSITE_HERO: ContentSpec(
        content_type=ContentType.WEBSITE_HERO,
        typical_sections=(
            "Hero Headline",
            "Subheadline",
            "Social Proof",
            "CTA",
        ),
        length_guidance="40-80 words",
        structural_rules=(
            "Hero Headline must be ≤ 10 words and name the primary outcome",
            "Subheadline handles one specific objection in ≤ 20 words",
            "One CTA only — no secondary links or alternative offers",
            "Social Proof is a single micro-element (number, logo, quote excerpt) — not a list",
        ),
        output_format="markdown",
        type_specific_instructions=(
            "Lead with the biggest outcome the user gets — not the product name or category. "
            "The Hero Headline appears above the fold: if it doesn't hook in three seconds the page fails. "
            "Subheadline narrows the promise to the specific audience and pre-empts their top objection. "
            "CTA copy names the action and removes friction: 'Start free — no card' beats 'Get Started'."
        ),
    ),

    ContentType.LANDING_PAGE: ContentSpec(
        content_type=ContentType.LANDING_PAGE,
        typical_sections=(
            "Hero",
            "Problem",
            "Solution",
            "Benefits",
            "Social Proof",
            "Objection Crusher",
            "CTA",
        ),
        length_guidance="300-600 words",
        structural_rules=(
            "Lead with the reader's pain — name the problem before the product",
            "Benefits section uses a scannable bullet list — maximum 5 bullets, outcome-first phrasing",
            "CTA must appear at least twice: once mid-page after Benefits, once at the very end",
            "Objection Crusher section names and dismantles the #1 purchase blocker with concrete specifics",
        ),
        output_format="sectioned_json",
        type_specific_instructions=(
            "Landing pages convert on specificity. Every vague claim kills a conversion. "
            "Replace 'fast' with a number. Replace 'easy' with '30 seconds.' "
            "The Objection Crusher is the most-skipped section in bad copy and the most important in good copy — "
            "write it last and spend the most effort on it. "
            "The final CTA should reference what the reader just learned, not just repeat the opening offer."
        ),
    ),

    ContentType.PRODUCT_PAGE: ContentSpec(
        content_type=ContentType.PRODUCT_PAGE,
        typical_sections=(
            "Product Title",
            "Hero Benefit",
            "Key Benefits",
            "Description",
            "Specifications",
            "CTA",
        ),
        length_guidance="150-350 words",
        structural_rules=(
            "Product Title is the first line and must include the exact product name",
            "Hero Benefit is one sentence stating the #1 measurable outcome",
            "Key Benefits bullet list: lead each bullet with the outcome, follow with the enabling feature",
            "Specifications section uses a consistent 'Label: value' format — one entry per line",
            "CTA names the specific action: 'Add to Cart', 'Request Demo', 'Start Free Trial'",
        ),
        output_format="sectioned_json",
        type_specific_instructions=(
            "Product pages sit at the bottom of the funnel — readers have intent, they need specifics to commit. "
            "Prioritise concrete numbers and comparisons over emotional language. "
            "If the product is technical, the Specifications section is non-negotiable. "
            "Benefits must be written as outcomes the buyer experiences, not features the product has."
        ),
    ),

    ContentType.EMAIL: ContentSpec(
        content_type=ContentType.EMAIL,
        typical_sections=(
            "Subject Line 1",
            "Subject Line 2",
            "Subject Line 3",
            "Preview Text",
            "Opening",
            "Problem",
            "Solution",
            "CTA",
        ),
        length_guidance="150-200 words body (subject lines and preview text are additional)",
        structural_rules=(
            "Produce exactly 3 subject-line variants: [Subject Line 1], [Subject Line 2], [Subject Line 3] — each ≤ 60 characters",
            "Produce one [Preview Text] section ≤ 50 characters — visible next to the subject in the inbox",
            "Body Opening must not begin with 'I hope' or any pleasantry — open with a punchy observation",
            "Single CTA only — no secondary links; every extra link halves click-through rate",
            "Plain prose style in the body — no markdown headers or bullet lists",
        ),
        output_format="sectioned_json",
        type_specific_instructions=(
            "EMAIL requires subject-line variants because open rate is determined by the subject line above all else. "
            "Write [Subject Line 1] as benefit-focused (what they gain). "
            "Write [Subject Line 2] as curiosity or pattern-interrupt (what surprises them). "
            "Write [Subject Line 3] as specificity-led (a concrete number or named outcome). "
            "[Preview Text] is the fragment visible in Gmail next to the subject — "
            "it must complement, not repeat, the subject line. "
            "Keep it under 50 characters or it gets cut off mid-word."
        ),
        variant_sections=(
            "Subject Line 1",
            "Subject Line 2",
            "Subject Line 3",
            "Preview Text",
        ),
    ),

    ContentType.AD_COPY: ContentSpec(
        content_type=ContentType.AD_COPY,
        typical_sections=(
            "Ad Angle 1",
            "Ad Angle 2",
            "Shared CTA",
        ),
        length_guidance="50-100 words per angle; 15-25 words for the Shared CTA",
        structural_rules=(
            "Produce exactly 2 ad angles: [Ad Angle 1] and [Ad Angle 2] — each self-contained with its own hook",
            "[Ad Angle 1] uses a pain-focused hook — make the reader feel the cost of their current situation",
            "[Ad Angle 2] uses an aspiration-focused hook — make the reader picture the outcome",
            "[Shared CTA] appears once at the end and applies to both angles",
            "First line of each angle must land alone — it is the only line a skimming reader sees",
        ),
        output_format="plain",
        type_specific_instructions=(
            "AD_COPY is seen for 2-3 seconds — the first line of each angle is all that matters. "
            "Produce both angles within the same response; they will be A/B tested against each other. "
            "Angle 1 hooks through pain: the reader should feel how much the problem is costing them right now. "
            "Angle 2 hooks through aspiration: the reader should visualise the version of their life after the fix. "
            "Do not use the same hook structure or emotional register for both angles."
        ),
        variant_sections=(
            "Ad Angle 1",
            "Ad Angle 2",
        ),
    ),

    ContentType.PROPOSAL: ContentSpec(
        content_type=ContentType.PROPOSAL,
        typical_sections=(
            "Executive Summary",
            "Problem Statement",
            "Proposed Solution",
            "Scope of Work",
            "Timeline",
            "Investment",
            "Next Steps",
        ),
        length_guidance="400-800 words",
        structural_rules=(
            "Include an [Investment] section with pricing tiers — use [PRICING_PLACEHOLDER] when exact figures are unknown",
            "Scope of Work must list deliverables as a bullet list — vague scope kills deals",
            "Timeline must name concrete milestones with named outputs, not phase names alone",
            "Every performance claim must carry a number: hours, percentage, or dollar figure",
            "Next Steps ends with one concrete action the prospect must take to proceed",
        ),
        output_format="sectioned_json",
        type_specific_instructions=(
            "PROPOSAL is a sales document — every section must move the prospect closer to signing. "
            "The [Investment] section is mandatory: include placeholder pricing tiers even when figures are not provided. "
            "Use [PRICING_PLACEHOLDER] where exact figures are unknown. "
            "Scope of Work boundaries prevent scope creep — explicitly state what is NOT included. "
            "The Executive Summary is the section most likely to be read first and last — "
            "it must stand alone as a complete argument for why the prospect should sign."
        ),
    ),

    ContentType.BLOG_INTRO: ContentSpec(
        content_type=ContentType.BLOG_INTRO,
        typical_sections=(
            "Hook",
            "Problem",
            "Promise",
            "Bridge",
        ),
        length_guidance="80-180 words",
        structural_rules=(
            "Hook must be a question, bold claim, or surprising statistic — never a definition or 'In today's world'",
            "Promise names exactly what the reader will know or be able to do by the end of the article",
            "Bridge is a transition sentence that earns the next scroll — not a CTA",
            "No explicit CTA in a blog intro — it builds trust, not conversions",
        ),
        output_format="markdown",
        type_specific_instructions=(
            "A blog intro earns the right to be read — it does not sell. "
            "The Hook must create a knowledge gap the reader needs to close. "
            "The Promise must be specific: not 'explore password management' but "
            "'by the end you will know exactly which password manager fits a solo founder's setup — "
            "and which three to skip.' "
            "The Bridge sentence makes continuing feel like the obvious next move."
        ),
    ),

    ContentType.SOCIAL_POST: ContentSpec(
        content_type=ContentType.SOCIAL_POST,
        typical_sections=(
            "Hook Line",
            "Body",
            "CTA or Engagement Question",
            "Hashtags",
        ),
        length_guidance="150-280 characters total (up to 500 for LinkedIn); 3-5 hashtags maximum",
        structural_rules=(
            "Hook Line must stand alone as compelling — it is the only text visible before 'See More'",
            "Write in punchy single lines — no paragraph blocks",
            "End with either a direct CTA or an engagement question — not both",
            "Hashtags section: 3-5 targeted tags maximum — no generic #marketing or #business",
        ),
        output_format="plain",
        type_specific_instructions=(
            "Social posts live and die by the Hook Line. "
            "It must be a pattern-interrupt — something unexpected in the reader's feed. "
            "The Body expands with one insight or story beat per line. "
            "The CTA or Engagement Question at the end drives a specific action: "
            "a save, a share, a comment, or a link click — pick one and commit to it."
        ),
    ),
}
