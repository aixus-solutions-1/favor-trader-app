"""
ai_coordinator.py - Claude API Integration for Favor Matching
=============================================================

This is the BRAIN of the favor trader app. It uses Claude to:
1. Understand what people offer and need
2. Find compatible matches between community members
3. Explain WHY matches make sense (transparency)

WHY AI FOR MATCHING?
Traditional matching uses keywords or categories. AI understands:
- "Can teach Python" matches "want to learn coding" (semantic match)
- "Have fresh tomatoes" matches "need ingredients for salsa" (inference)
- "Free on weekends" aligns with "need help Saturday" (context)

TEACHING POINT: This is a practical example of using LLMs for
coordination tasks - exactly the kind of automation that helps
communities self-organize without complex software.

CUSTOMIZATION IDEAS:
- Add location awareness for in-person favors
- Consider time availability matching
- Factor in past successful exchanges
- Add skills/interests profiling
"""

import os
import json
from typing import Optional
import anthropic
from models import Favor, FavorType, Match

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------

# Get API key from environment variable
# NEVER hardcode API keys in source code!
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Which Claude model to use
# claude-sonnet-4-20250514: Good balance of speed and capability
# claude-opus-4-20250514: Most capable, use for complex matching
MODEL = "claude-sonnet-4-20250514"


def get_client() -> Optional[anthropic.Anthropic]:
    """
    Create an Anthropic API client.
    
    Returns None if API key isn't configured - allows the app
    to run in "demo mode" without AI matching.
    """
    if not ANTHROPIC_API_KEY:
        print("⚠️ ANTHROPIC_API_KEY not set - AI matching disabled")
        return None
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


# ---------------------------------------------------------------------------
# CORE MATCHING LOGIC
# ---------------------------------------------------------------------------

def find_matches_for_favor(new_favor: Favor, all_favors: list[Favor]) -> list[dict]:
    """
    Find potential matches for a newly posted favor.
    
    HOW IT WORKS:
    1. Gather all active favors of the OPPOSITE type
       (if new favor is an offer, look at requests, and vice versa)
    2. Send them to Claude with the new favor
    3. Claude analyzes compatibility and returns ranked matches
    4. Return structured match data for storage
    
    TEACHING POINT: This is "few-shot prompting" in action.
    We give Claude examples of what good output looks like,
    and it follows the pattern.
    
    Args:
        new_favor: The just-posted favor to find matches for
        all_favors: All active favors in the system
        
    Returns:
        List of match dictionaries with scores and reasoning
    """
    client = get_client()
    if not client:
        return []  # No AI available, return empty matches
    
    # Determine what we're looking for
    # Offers match with Requests, Requests match with Offers
    target_type = FavorType.REQUEST if new_favor.favor_type == FavorType.OFFER else FavorType.OFFER
    
    # Filter to potential matches (opposite type, not same user)
    candidates = [
        f for f in all_favors
        if f.favor_type == target_type 
        and f.user_id != new_favor.user_id
        and f.id != new_favor.id
    ]
    
    if not candidates:
        return []  # No potential matches exist
    
    # Build the prompt for Claude
    # TEACHING POINT: Clear, structured prompts get better results
    prompt = build_matching_prompt(new_favor, candidates)
    
    try:
        # Call Claude API
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        
        # Parse Claude's response into structured data
        return parse_matching_response(response.content[0].text, candidates)
        
    except Exception as e:
        print(f"AI matching error: {e}")
        return []


def build_matching_prompt(new_favor: Favor, candidates: list[Favor]) -> str:
    """
    Construct the prompt sent to Claude for matching.
    
    PROMPT ENGINEERING PRINCIPLES USED:
    1. Clear role definition ("You are a community coordinator")
    2. Specific task description
    3. Structured input format
    4. Explicit output format with examples
    5. Scoring criteria explained
    
    TEACHING POINT: Good prompts are like good specs - 
    unambiguous, complete, and example-driven.
    """
    
    # Format the new favor
    favor_type = "OFFER" if new_favor.favor_type == FavorType.OFFER else "REQUEST"
    
    # Format candidate favors
    candidates_text = "\n".join([
        f"[ID:{f.id}] {f.title}: {f.description}"
        for f in candidates
    ])
    
    return f"""You are a community coordinator helping match people who can help each other.

A community member just posted this {favor_type}:
Title: {new_favor.title}
Description: {new_favor.description}
Category: {new_favor.category}

Here are the active {"REQUESTS" if favor_type == "OFFER" else "OFFERS"} from other community members:
{candidates_text}

Your task: Find the best matches and explain why they're compatible.

SCORING GUIDE:
- 90-100: Perfect match (exact skill/need alignment)
- 70-89: Strong match (related skills, likely helpful)
- 50-69: Possible match (some relevance, worth considering)
- Below 50: Don't include (too weak)

Respond with ONLY a JSON array of matches, ordered by score (highest first).
Include up to 3 matches maximum. If no good matches exist, return empty array [].

Format:
[
  {{
    "favor_id": <ID number>,
    "score": <0-100>,
    "reasoning": "<1-2 sentences explaining the match>"
  }}
]

JSON response:"""


def parse_matching_response(response_text: str, candidates: list[Favor]) -> list[dict]:
    """
    Parse Claude's response into structured match data.
    
    TEACHING POINT: Always validate AI output! Claude usually
    follows instructions, but you should handle edge cases:
    - Invalid JSON
    - IDs that don't exist
    - Scores outside expected range
    
    Defensive parsing prevents crashes and bad data.
    """
    try:
        # Clean up response (Claude sometimes adds markdown)
        cleaned = response_text.strip()
        if cleaned.startswith("```"):
            # Remove markdown code blocks
            cleaned = cleaned.split("```")[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        
        matches = json.loads(cleaned)
        
        # Validate and clean each match
        valid_candidate_ids = {f.id for f in candidates}
        validated_matches = []
        
        for match in matches:
            # Check required fields exist
            if not all(k in match for k in ["favor_id", "score", "reasoning"]):
                continue
                
            # Validate favor_id exists
            if match["favor_id"] not in valid_candidate_ids:
                continue
                
            # Clamp score to valid range
            score = max(0, min(100, int(match["score"])))
            
            validated_matches.append({
                "favor_id": match["favor_id"],
                "score": score,
                "reasoning": str(match["reasoning"])[:500]  # Limit length
            })
        
        return validated_matches
        
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Failed to parse AI response: {e}")
        print(f"Raw response: {response_text[:200]}...")
        return []


# ---------------------------------------------------------------------------
# CONVERSATION FEATURES (FUTURE EXPANSION)
# ---------------------------------------------------------------------------

def facilitate_introduction(offer: Favor, request: Favor) -> str:
    """
    Generate a friendly introduction message between matched users.
    
    FUTURE FEATURE: When both users accept a match, Claude can
    craft a personalized introduction that highlights:
    - What each person brings to the exchange
    - Suggested next steps
    - Conversation starters
    
    This reduces awkwardness and helps exchanges actually happen.
    """
    client = get_client()
    if not client:
        return "You've been matched! Reach out to coordinate your exchange."
    
    prompt = f"""Write a brief, friendly introduction message for two community members who have been matched for a favor exchange.

PERSON OFFERING: {offer.user.name if offer.user else "Community member"}
Their offer: {offer.title} - {offer.description}

PERSON REQUESTING: {request.user.name if request.user else "Community member"}  
Their request: {request.title} - {request.description}

Write a warm 2-3 sentence introduction that:
1. Acknowledges what each person brings
2. Suggests a simple next step
3. Keeps it casual and friendly

Introduction:"""

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"Introduction generation error: {e}")
        return "You've been matched! Reach out to coordinate your exchange."


def suggest_favor_description(rough_idea: str) -> str:
    """
    Help users write better favor descriptions.
    
    FUTURE FEATURE: When someone starts typing a vague favor
    like "help with computer stuff", Claude can suggest a more
    specific, matchable description.
    
    Better descriptions = better matches = more successful exchanges.
    """
    client = get_client()
    if not client:
        return rough_idea
    
    prompt = f"""A community member wants to post a favor but their description is vague:
"{rough_idea}"

Suggest a clearer, more specific version that would help find good matches.
Include: what specifically, approximate time commitment, any requirements.

Keep it natural and conversational (not corporate).
Just provide the improved description, no explanation needed.

Improved description:"""

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"Suggestion generation error: {e}")
        return rough_idea
