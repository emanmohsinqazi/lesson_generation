import random
from app.models.lesson import SkillSpec

# Hardcoded skill sets by color
SKILLS_BY_COLOR = {
    "Green": ["eliminate", "extract", "identify", "retrieve"],
    "Blue": ["categorise", "compare", "connect", "rank", "sequence"],
    "Yellow": ["amplify", "exemplify", "explain", "validate", "verify"],
    "Orange": ["adjective", "adverb", "conjunction", "preposition", "target vocabulary", "verbs"],
    "Red": ["combine", "complete", "designate", "elaborate", "generalise",
            "generate questions", "hypothesis", "imagine", "infer",
            "integrate", "judge", "new perspective", "summarize"]
}

# Your fixed preferred blocks order
PREFERRED_BLOCKS = ["MapIt", "SayIt", "BuildIt"]

# Difficulty thresholds for colors
# 0.0 → 0.3 → Green
# 0.3 → 0.5 → Blue
# 0.5 → 0.7 → Yellow
# 0.7 → 0.9 → Orange
# >0.9 → Red
def pick_color_by_difficulty(difficulty: float) -> str:
    if difficulty <= 0.3:
        return "Green"
    elif difficulty <= 0.5:
        return "Blue"
    elif difficulty <= 0.7:
        return "Yellow"
    elif difficulty <= 0.9:
        return "Orange"
    else:
        return "Red"


def build_skill_sequence(difficulty: float, step_count: int) -> list[SkillSpec]:
    """
    Build a list of SkillSpec objects matching:
    - Color based on difficulty
    - Preferred blocks in order: MapIt → SayIt → BuildIt
    - Random skill from color for each block
    """
    color = pick_color_by_difficulty(difficulty)
    skills_pool = SKILLS_BY_COLOR[color]

    skill_sequence = []

    for i in range(step_count):
        block_type = PREFERRED_BLOCKS[i % len(PREFERRED_BLOCKS)]
        skill_name = random.choice(skills_pool)
        # Example icon and description: you may enrich this later
        skill_spec = SkillSpec(
            name=skill_name,
            description=f"Thinking skill: {skill_name}",
            block_type=block_type,
            color=color,
            example_question=f"What can you do with {skill_name}?",
            icon_url=f"https://cdn.structural-learning.com/icons/{color.lower()}_{skill_name}.svg"
        )
        skill_sequence.append(skill_spec)

    return skill_sequence
