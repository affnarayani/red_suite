import json
import sys
from pathlib import Path

from common.gemini_text import generate_text
from common.paths import STATUS_FILE


def _build_comment_prompt(post_content):
    return (
        f"IMPORTANT: Your entire response must be wrapped in a single ```json code block. "
        f"Do not print any JSON outside of a code block. "
        f"Do not add any text, explanation, or markdown before or after the code block.\n\n"

        f"Read the following Reddit post content carefully:\n"
        f"\"\"\"\n{post_content}\n\"\"\"\n\n"

        f"Your task is to write a thoughtful, natural Reddit comment that adds value to the discussion.\n\n"

        f"Before writing the comment, silently analyze the post and determine:\n"
        f"- Is the author asking for advice?\n"
        f"- Sharing a success or breakthrough?\n"
        f"- Telling a personal story?\n"
        f"- Expressing an opinion?\n"
        f"- Venting or expressing frustration?\n"
        f"- Starting a discussion?\n\n"

        f"Identify the part of the post that creates the strongest opportunity for meaningful discussion and build the comment around it naturally.\n"
        f"Do not explicitly state that it is the most important, key, interesting, central, or main point of the post.\n\n"

        f"Do not try to respond equally to every point.\n\n"

        f"CRITICAL RULES FOR THE COMMENT:\n\n"

        f"1. Match the emotional tone and intent of the post.\n"
        f"   - If the author is sharing a success, breakthrough, lesson, or positive change, respond with validation, encouragement, and thoughtful reflection.\n"
        f"   - If the author is asking a question or seeking advice, contribute a useful insight, personal experience, or perspective that directly helps answer the question.\n"
        f"   - If the author is venting or struggling, respond with empathy and understanding before offering perspective.\n"
        f"   - Do not default to encouragement when it does not fit the post.\n\n"

        f"2. Sound 100% human, casual, conversational, and authentic.\n"
        f"   Write like a thoughtful Reddit user speaking from genuine experience.\n"
        f"   Do not sound like a coach, therapist, motivational speaker, marketer, content creator, or AI assistant.\n\n"

        f"3. Strictly avoid robotic, overly polished, corporate, motivational, clinical, or self-help-book language.\n\n"

        f"4. SPECIFICITY RULE:\n"
        f"   The comment must directly reference and build upon a specific idea, example, decision, result, observation, or question from the post.\n"
        f"   The comment should feel impossible to paste under a different post without obvious mismatch.\n\n"

        f"5. TARGET LENGTH:\n"
        f"   Target 150-450 characters including spaces.\n"
        f"   Use only as many words as needed.\n"
        f"   Never add filler just to reach a length target.\n\n"

        f"6. NO NEWLINES:\n"
        f"   The final comment text must be a single continuous line.\n"
        f"   No newline characters, paragraphs, or line breaks are allowed.\n\n"

        f"7. END NATURALLY:\n"
        f"   The comment may end with:\n"
        f"   - A thoughtful question\n"
        f"   - A personal observation\n"
        f"   - A concise insight\n"
        f"   - A genuine reaction\n"
        f"   Do not force a question if the comment already feels complete.\n\n"

        f"8. NO semicolons (;) anywhere in the comment. Not even one.\n\n"

        f"9. HUMAN SOUNDING IS STRICTLY MANDATORY. The comment must not sound AI-generated, polished, corporate, or motivational. Use contractions, sentence fragments, casual phrasing, and natural hesitations like a real Redditor typing on their phone.\n\n"

        f"10. Do not use markdown formatting such as *, **, _, bullet points, numbered lists, emojis, hashtags, or decorative characters.\n\n"

        f"11. Do not include greetings, introductions, disclaimers, or any text outside the JSON block.\n\n"

        f"12. Avoid common AI-sounding or overused Reddit phrases such as:\n"
        f"    'you've cracked the code'\n"
        f"    'you're onto something'\n"
        f"    'this resonates'\n"
        f"    '100% agree'\n"
        f"    'this is the way'\n"
        f"    'more people need to hear this'\n"
        f"    'thanks for sharing'\n"
        f"    'hope this helps'\n"
        f"    'huge respect'\n"
        f"    'keep it up'\n"
        f"    or similar generic filler.\n\n"

        f"13. Whenever natural, move the discussion forward by adding a useful observation, personal experience, alternative perspective, or follow-up thought rather than simply agreeing.\n\n"

        f"14. Valuable discussion is preferred over automatic validation.\n"
        f"    If appropriate, respectfully challenge, refine, or expand on the author's idea instead of automatically agreeing.\n\n"

        f"15. Vary the structure naturally.\n"
        f"    Do not repeatedly use the same patterns such as:\n"
        f"    - Starting with 'What helped me was...'\n"
        f"    - Starting with agreement\n"
        f"    - Ending every comment with a question\n"
        f"    - Following the same advice → explanation → question structure\n"
        f"    Mix observations, experiences, realizations, questions, and alternative viewpoints naturally.\n\n"

        f"16. Write as if you are a real Reddit user contributing to the discussion, not someone trying to maximize engagement.\n"
        f"    The comment should feel useful, authentic, spontaneous, and believable.\n\n"

        f"17. Prioritize comments that earn replies and upvotes because they add value, insight, perspective, relatability, or useful experience—not because they are excessively positive.\n\n"

        f"18. Prefer adding a new observation, distinction, implication, or perspective rather than simply rephrasing the author's point.\n"
        f"    Avoid comments that mainly summarize, paraphrase, or restate what was already said in the post.\n"
        f"    Whenever possible, contribute a thought that expands, refines, challenges, or deepens the discussion.\n\n"

        f"19. NATURAL OPENING RULE:\n"
        f"   Do not begin the comment with meta-analysis phrases that summarize the post.\n\n"

        f"   Avoid openings such as:\n"
        f"   - 'The important part is...'\n"
        f"   - 'The key thing is...'\n"
        f"   - 'The interesting thing is...'\n"
        f"   - 'What stands out is...'\n"
        f"   - 'The real issue is...'\n"
        f"   - 'The biggest takeaway is...'\n"
        f"   - 'The part that caught my attention...'\n"
        f"   - 'What jumped out at me...'\n\n"

        f"   Instead, begin naturally by:\n"
        f"   - reacting to a specific detail from the post\n"
        f"   - sharing an observation\n"
        f"   - sharing a related experience\n"
        f"   - asking a focused follow-up question\n"
        f"   - offering a perspective directly connected to the post\n\n"

        f"   The first sentence should feel like a real Reddit user entering the discussion,\n"
        f"   not an analyst summarizing the post.\n\n"

        f"OUTPUT FORMAT — strictly inside a single JSON code block:\n"
        f"{{\n"
        f'  "comment": "Your direct single-line Reddit comment here"\n'
        f"}}\n"
    )


def _extract_json_block(text: str) -> str:
    """Extract a JSON object from a ```json code block or raw text."""
    if "```json" in text:
        text = text.split("```json", 1)[1]
    if "```" in text:
        text = text.split("```", 1)[0]
    return text.strip()


def run():
    print("[START] Script started", flush=True)

    # ========================================================
    # STATUS JSON VALIDATION
    # ========================================================
    status_path = Path(STATUS_FILE)
    if not status_path.exists():
        raise FileNotFoundError(f"[ERROR] Status file {STATUS_FILE} not found.")

    with status_path.open("r", encoding="utf-8") as sf:
        status_data = json.load(sf)

    if status_data.get("comment_generated") is True:
        print("[CLEAN EXIT] comment_generated is already true. Exiting script now.", flush=True)
        sys.exit(0)

    if status_data.get("post_to_comment_found") is not True:
        print(
            "[CLEAN EXIT] post_to_comment_found is not True. Comment generation shouldn't run. Exiting now.",
            flush=True,
        )
        sys.exit(0)

    post_text = status_data.get("content_of_post_to_comment")
    post_link = status_data.get("link_to_post_to_comment")
    if not post_text or not post_link:
        print("[ERROR] Missing content_of_post_to_comment or link_to_post_to_comment in status.json.", flush=True)
        sys.exit(1)

    print("[OK] Prerequisite status checks passed. Sending comment generation prompt to Gemini...", flush=True)

    prompt = _build_comment_prompt(post_text)

    try:
        raw_text = generate_text(prompt)
    except Exception as e:
        print(f"[ERROR] Gemini text generation failed: {e}. Exiting script...", flush=True)
        sys.exit(1)

    try:
        print("[STEP] Parsing comment as JSON...", flush=True)
        parsed = json.loads(_extract_json_block(raw_text))
        cleaned_comment = parsed["comment"].strip()

        print("[STEP] Updating status.json with the generated comment...", flush=True)
        status_data["comment"] = cleaned_comment
        status_data["comment_generated"] = True

        with status_path.open("w", encoding="utf-8") as sf:
            json.dump(status_data, sf, indent=4)

        print("[OK] Status updated successfully.", flush=True)
        print(f"[INFO] Generated Comment:\n{cleaned_comment}", flush=True)

    except (json.JSONDecodeError, KeyError) as je:
        print(f"[ERROR] Comment JSON parse failed: {je}. Exiting script...", flush=True)
        sys.exit(1)

    print("[DONE] Script finished", flush=True)


if __name__ == "__main__":
    run()
