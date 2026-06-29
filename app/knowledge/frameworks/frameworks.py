"""
Copywriting framework definitions.

Each key matches the Framework enum value (lowercase). Add new frameworks here
and they automatically flow through to library.py without any other changes.
"""

from __future__ import annotations

FRAMEWORKS_DATA: dict[str, dict] = {
    # ------------------------------------------------------------------
    "pas": {
        "name": "PAS",
        "full_name": "Problem → Agitate → Solution",
        "best_for": [
            "Pain-driven products where the problem is felt before the solution is considered",
            "Cold traffic and problem-aware audiences who know something is wrong but haven't committed to a fix",
            "Direct-response email, ad copy, and short landing pages where you must convert fast",
            "Competitive markets where leading with pain cuts through feature-parity noise",
        ],
        "structure": [
            {
                "step": "Problem",
                "description": "Name the specific, felt pain in the audience's own words — not your marketing language. The reader should feel instantly seen.",
            },
            {
                "step": "Agitate",
                "description": "Expand the true cost of the problem: time lost, money wasted, relationships strained, opportunities forfeited. Specificity is the multiplier. Never be vague here.",
            },
            {
                "step": "Solution",
                "description": "Position your product as the logical, inevitable exit. Lead with the outcome, then the mechanism. Prove it briefly — one sharp data point beats three paragraphs.",
            },
        ],
        "mini_example": (
            "Your 9 AM standup ends at 9:47. Again.\n"
            "That's 310 hours of senior engineer time vaporised every year — on status updates "
            "that half the team ignores.\n"
            "Acme replaces your daily standup with a 4-minute async check-in and auto-generates "
            "the recap. Your engineers start coding at 9:01."
        ),
        "avoid_when": [
            "Luxury and aspirational products where desire — not pain — drives the purchase decision",
            "Audiences who are completely unaware they have the problem (they will feel attacked, not seen)",
            "Brand-building campaigns where emotional resonance and identity matter more than problem-solving",
            "Products with no clear pain point: celebration gifts, entertainment, purely hedonic purchases",
        ],
    },

    # ------------------------------------------------------------------
    "aida": {
        "name": "AIDA",
        "full_name": "Attention → Interest → Desire → Action",
        "best_for": [
            "Ads, emails, and landing pages where you must earn each additional second of attention",
            "Cold outreach and top-of-funnel content where the reader has no prior relationship with the brand",
            "Short- to medium-length copy with a single, clear call to action",
            "Any format where the reader can easily leave — social ads, display, email subject lines",
        ],
        "structure": [
            {
                "step": "Attention",
                "description": "Interrupt the reader's current mental state with a hook that is specific, surprising, or immediately relevant. Generic openings are invisible.",
            },
            {
                "step": "Interest",
                "description": "Give them a reason to keep reading by connecting to something they already care about — a problem they recognise, a result they want, or a belief they hold.",
            },
            {
                "step": "Desire",
                "description": "Move from 'this is interesting' to 'I want this' by making the outcome visceral and personal. Use specifics, proof, and before/after contrast.",
            },
            {
                "step": "Action",
                "description": "Name one specific next step and remove the friction around it. The CTA should feel like the obvious, low-risk move — not a commitment.",
            },
        ],
        "mini_example": (
            "Your engineers spend 6 hours a week in meetings that could have been a Slack message.\n"
            "Acme's async check-in takes 4 minutes and auto-generates the daily recap — "
            "no facilitation, no follow-up emails.\n"
            "312 engineering teams have cut meeting time by 80% in their first month.\n"
            "Try Acme free for 14 days — no credit card, no setup call."
        ),
        "avoid_when": [
            "Long-form B2B proposals where a committee makes the decision over multiple weeks",
            "Purely educational content where conversion is not the immediate goal",
            "Relationship-driven sales where a single CTA would feel pushy or premature",
            "Complex high-ticket offers that require extensive objection-handling before the ask",
        ],
    },

    # ------------------------------------------------------------------
    "bab": {
        "name": "BAB",
        "full_name": "Before → After → Bridge",
        "best_for": [
            "Transformation-focused products where the contrast between current and desired state is stark and personal",
            "SaaS tools, coaching, health, and productivity products with a clear before/after outcome",
            "Audiences who are dissatisfied but not yet in acute pain — they can feel the 'after' more than they can name the 'before'",
            "Hero sections, email subject lines, and social proof headlines where you need fast emotional contrast",
        ],
        "structure": [
            {
                "step": "Before",
                "description": "Describe the reader's current reality with enough specificity that they feel seen — not diagnosed. Use their language, not clinical detachment.",
            },
            {
                "step": "After",
                "description": "Paint the desired outcome so vividly they can feel the relief before they buy. Make it concrete and personal, not abstract and generic.",
            },
            {
                "step": "Bridge",
                "description": "Explain how your product makes the transition from 'before' to 'after' reliable, fast, and achievable for someone exactly like them.",
            },
        ],
        "mini_example": (
            "Before: Your calendar owns your day. Three standups, two syncs, "
            "one all-hands — and actual work happens after 4 PM.\n"
            "After: Your team knows exactly what to do each morning. Meetings are "
            "decisions, not updates. You shipped on Friday.\n"
            "Acme makes the 'after' your default — async check-ins, automatic "
            "recaps, zero calendar bloat."
        ),
        "avoid_when": [
            "Commodities and utilities where there is no meaningful transformation (the after isn't dramatically different from the before)",
            "Abstract infrastructure products (cloud storage, APIs) where the 'after' is technical, not emotional",
            "Products targeting buyers whose current state is already good — the 'before' frame requires dissatisfaction",
            "B2B technical audiences who distrust emotional framing and respond better to data",
        ],
    },

    # ------------------------------------------------------------------
    "fab": {
        "name": "FAB",
        "full_name": "Features → Advantages → Benefits",
        "best_for": [
            "Product pages and comparison pages where technical buyers are evaluating specs",
            "B2B sales materials targeting decision-makers who need to justify the purchase rationally",
            "Markets where features are a genuine differentiator and the audience will ask 'but how does it actually work?'",
            "Upsell copy where the buyer already understands the category and needs a reason to choose the upgrade",
        ],
        "structure": [
            {
                "step": "Feature",
                "description": "State what the product has or does — the objective specification. Be precise. Vague features ('powerful engine', 'smart algorithm') are not features.",
            },
            {
                "step": "Advantage",
                "description": "Explain what this feature means in context — how it works differently or better than the alternative (including 'doing nothing'). This is the mechanism.",
            },
            {
                "step": "Benefit",
                "description": "Articulate the personal payoff to the buyer: the time saved, the risk removed, the outcome achieved. This is the 'so what' that closes the loop.",
            },
        ],
        "mini_example": (
            "Acme transcribes and indexes every standup automatically [Feature].\n"
            "That means no one needs to take notes, send a recap email, or re-explain "
            "decisions in Slack [Advantage].\n"
            "Your engineers arrive at their desks with a clear task list and ship "
            "an hour earlier every day [Benefit]."
        ),
        "avoid_when": [
            "Top-of-funnel emotional copy where the audience doesn't yet know they need the category",
            "Luxury and lifestyle products where the feeling of ownership matters more than the specification",
            "Short-form ads where the FAB chain requires more words than the format allows",
            "Audiences who buy on trust and reputation rather than feature evaluation",
        ],
    },

    # ------------------------------------------------------------------
    "four_ps": {
        "name": "FOUR_PS",
        "full_name": "Promise → Picture → Proof → Push",
        "best_for": [
            "Long-form sales pages and video sales letters (VSLs) where depth earns the conversion",
            "High-ticket offers where the reader needs to be thoroughly convinced before committing",
            "Skeptical or burned audiences who have tried alternatives that didn't deliver",
            "Products with strong social proof and case study material to draw from",
        ],
        "structure": [
            {
                "step": "Promise",
                "description": "Open with the headline promise — make it big, specific, and credible. It must answer 'what's in this for me?' in the first five seconds.",
            },
            {
                "step": "Picture",
                "description": "Make the reader experience the future state emotionally before they've bought. Use sensory language, specific scenarios, and second-person voice.",
            },
            {
                "step": "Proof",
                "description": "Back the promise with the most compelling evidence available: customer results, data, case studies, demos, or expert endorsement. Never rely on the promise alone.",
            },
            {
                "step": "Push",
                "description": "Drive action by reframing the cost of inaction and reducing the perceived risk of acting. A strong guarantee at this stage can close the hesitant buyer.",
            },
        ],
        "mini_example": (
            "Get 6 hours of engineering time back — every single week [Promise].\n"
            "Imagine opening your laptop to a prioritised task list instead of "
            "three meeting invites and a Slack thread asking what happened yesterday [Picture].\n"
            "312 teams have eliminated their daily standup using Acme. DataCo "
            "shipped their Q3 roadmap two weeks early [Proof].\n"
            "Start free for 14 days. If you don't reclaim 6 hours in week one, "
            "we'll refund your first month — no questions asked [Push]."
        ),
        "avoid_when": [
            "Commodity products with thin margins where the long-form format is disproportionate to the price point",
            "Short-form copy formats (ads, social posts) where there is no room for Picture and Proof",
            "Committee B2B decisions where the buying process involves multiple stakeholders over months",
            "Audiences in early awareness who don't yet believe the promise is achievable",
        ],
    },

    # ------------------------------------------------------------------
    "pastor": {
        "name": "PASTOR",
        "full_name": "Problem → Amplify → Story → Transformation → Offer → Response",
        "best_for": [
            "High-ticket offers — consulting, courses, enterprise software — where trust must be earned before the price is revealed",
            "Complex products with multiple objections that each need to be addressed in sequence",
            "Sales pages targeting audiences who have already tried alternatives that failed them",
            "Products with rich customer transformation stories and strong testimonial evidence",
        ],
        "structure": [
            {
                "step": "Problem",
                "description": "Identify and name the specific, current problem the audience is living with. Make it concrete: what happened this week because this problem exists?",
            },
            {
                "step": "Amplify",
                "description": "Expand the consequences of not solving it now. This is not fearmongering — it is an honest accounting of what the problem costs over time: compounding losses, missed milestones, eroding confidence.",
            },
            {
                "step": "Story",
                "description": "Tell a transformation story — ideally a real customer's — that shows someone exactly like the reader going through the problem and reaching the other side. The story is the proof of concept.",
            },
            {
                "step": "Transformation",
                "description": "Validate the transformation with hard evidence: specific results, before/after metrics, testimonials that name the stakes. Make the outcome feel repeatable, not exceptional.",
            },
            {
                "step": "Offer",
                "description": "Detail exactly what they receive — every component, every deliverable. Specificity here removes the fear of the unknown and makes the price feel anchored.",
            },
            {
                "step": "Response",
                "description": "Make the call to action unambiguous: what to click, what happens immediately after, and what risk they carry (ideally: none). A strong guarantee belongs here.",
            },
        ],
        "mini_example": (
            "Your best engineers are leaving — not for more money, but because of the meetings [Problem].\n"
            "At 15 wasted hours per person per month, a 10-person team loses 150 productive hours "
            "before a single line of code ships. That's a missed release every quarter [Amplify].\n"
            "DataCo's CTO was two engineers down and behind on three projects when she implemented Acme. "
            "Within 60 days, meeting time dropped 80% and the team shipped their backlog [Story].\n"
            "'We went from 22 meetings a week to 4. Two engineers rescinded their resignations.' "
            "— Sarah K., VP Engineering, DataCo [Transformation].\n"
            "Acme includes async check-ins, automatic action-item capture, decision logging, "
            "and native Jira and Linear integration. Unlimited users, one flat monthly fee [Offer].\n"
            "Start free for 14 days. If meeting time doesn't drop measurably in week one, "
            "cancel with one click — no invoice, no conversation required [Response]."
        ),
        "avoid_when": [
            "Low-consideration, low-price purchases where the depth of PASTOR is disproportionate to the decision",
            "Short-form ad copy where there is no room to develop the Story and Transformation stages",
            "Audiences in very early awareness who don't yet recognise the problem — they won't feel the Amplify stage",
            "Products with weak or generic social proof — PASTOR requires real transformation evidence to land",
        ],
    },
}
