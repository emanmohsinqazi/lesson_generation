# import os
# import json

# def enrich_steps(skill_block_list):
    
#     base_dir = os.path.dirname(__file__)
#     json_path = os.path.abspath(
#         os.path.join(base_dir, "../../../data/skills/enhanced_skills_metadata.json")
#     )

#     print(f" Loading JSON from: {json_path}")

#     with open(json_path) as f:
#         enhanced_skills_data = json.load(f)

#     # Loop through each OpenAI-generated step
#     for item in skill_block_list:
#         step_num = item["step"]
#         skill = item["skill"].lower().strip()
#         color = item["color"].strip().capitalize()

#         found = False

        
#         color_data = enhanced_skills_data.get(color)
#         if color_data:
#             for entry in color_data.get("skills", []):
#                 entry_skill = entry.get("skill", "").lower().strip()
#                 if entry_skill == skill:
#                     print(f"\n MATCH for Step {step_num} | Color: {color} | Skill: {skill}")
#                     print(json.dumps(entry, indent=2))
#                     found = True
#                     break

#         if not found:
#             print(f"\n  No match found for Step {step_num}: color='{color}' skill='{skill}'")
import os
import json

def enrich_steps(skill_block_list):
    base_dir = os.path.dirname(__file__)
    json_path = os.path.abspath(
        os.path.join(base_dir, "../../../data/skills/enhanced_skills_metadata.json")
    )

    with open(json_path) as f:
        enhanced_skills_data = json.load(f)

    enrichment_results = []

    for item in skill_block_list:
        step_num = item["step"]
        skill = item["skill"].lower().strip()
        color = item["color"].strip().capitalize()

        matched_entry = None

        color_data = enhanced_skills_data.get(color)
        if color_data:
            for entry in color_data.get("skills", []):
                entry_skill = entry.get("skill", "").lower().strip()
                if entry_skill == skill:
                    matched_entry = entry
                    break

        if matched_entry:
            enrichment_results.append({
                "step": step_num,
                "color": color,
                "skill": skill,
                "enrichment": matched_entry
            })
        else:
            enrichment_results.append({
                "step": step_num,
                "color": color,
                "skill": skill,
                "enrichment": {}
            })

    return enrichment_results
