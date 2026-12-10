"""Step 0 (Look): a vision-language model describes each claim image.

Serve Qwen2.5-VL-7B-Instruct with vLLM on localhost:8010 (served name `qwen-vl`), then:
    python describe_images.py            -> image_descriptions.json
The model is told to describe, not to judge, so the description is evidence, not a verdict.
"""
import base64, json, re
from pathlib import Path
from openai import OpenAI

HERE = Path(__file__).parent
client = OpenAI(base_url="http://localhost:8010/v1", api_key="EMPTY", timeout=600)
LEAK = re.compile(r"snopes|fact[- ]?check|debunk", re.I)

PROMPT = (
    "You are an image analyst helping a fact-checker. A news claim refers to this image.\n"
    "Claim: {claim}\n\n"
    "Describe ONLY what is visible. Do not say whether the claim is true. Return JSON with keys:\n"
    '"content": what the image shows (people, objects, place, action), 2-4 sentences;\n'
    '"people": names of well-known people you can recognise, or [] if unsure;\n'
    '"visible_text": any text, captions, logos, dates or watermarks, copied exactly;\n'
    '"image_type": photo, screenshot of a social media post, illustration, collage or other;\n'
    '"era_clues": clues about when it was taken (clothes, cars, image quality, colour);\n'
    '"manipulation_signs": signs of editing or AI generation (warped hands or text, odd lighting, '
    'mismatched edges), or "none visible";\n'
    '"matches_claim": which parts of the claim the image does and does not show.'
)

def describe(rec):
    b64 = base64.b64encode((HERE / rec["image"]).read_bytes()).decode()
    r = client.chat.completions.create(
        model="qwen-vl", temperature=0, seed=0, max_tokens=600,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            {"type": "text", "text": PROMPT.format(claim=rec["claim"])}]}])
    txt = r.choices[0].message.content or "{}"
    try:
        d = json.loads(txt)
    except json.JSONDecodeError:
        d = {"content": txt}
    flat = " ".join(f"{k}: {v}" for k, v in d.items() if v not in ("", [], None))
    return {"id": rec["id"], "description": d, "text": LEAK.sub("[removed]", flat),
            "tokens": r.usage.prompt_tokens + r.usage.completion_tokens}

if __name__ == "__main__":
    claims = [r for r in json.load(open(HERE / "image_claims.json")) if "image" in r]
    out = []
    for rec in claims:
        out.append(describe(rec))
        print(rec["id"], out[-1]["text"][:120], flush=True)
    json.dump(out, open(HERE / "image_descriptions.json", "w"), indent=1, ensure_ascii=False)
    print(len(out), "descriptions written")
