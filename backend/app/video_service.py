import os
import re
import json
import time
import mimetypes
from pathlib import Path
from typing import Optional, List
import requests
import cv2
from moviepy.editor import VideoFileClip, concatenate_videoclips
from openai import OpenAI
from sqlalchemy.orm import Session
from datetime import datetime

from .models import Video

# Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PLANNER_MODEL = os.getenv("PLANNER_MODEL", "gpt-4o")
SORA_MODEL = "sora-2"
SIZE = "1280x720"
API_BASE = "https://api.openai.com/v1"
POLL_INTERVAL_SEC = 2
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

PLANNER_SYSTEM_INSTRUCTIONS = r"""
You are a senior prompt director for Sora 2. Your job is to transform:
- a Base prompt (broad idea),
- a fixed generation length per segment (seconds),
- and a total number of generations (N),

into **N crystal-clear shot prompts** with **maximum continuity** across segments.

Rules:
1) Return **valid JSON** only. Structure:
   {
     "segments": [
       {
         "title": "Generation 1",
         "seconds": 6,
         "prompt": "<prompt block to send into Sora>"
       },
       ...
     ]
   }
   - `seconds` MUST equal the given generation length for ALL segments.
   - `prompt` should include a **Context** section for model guidance AND a **Prompt** line for the shot itself,
     exactly like in the example below.
2) Continuity:
   - Segment 1 starts fresh from the BASE PROMPT.
   - Segment k (k>1) must **begin exactly at the final frame** of segment k-1.
   - Maintain consistent visual style, tone, lighting, and subject identity unless explicitly told to change.
3) Safety & platform constraints:
   - Do not depict real people (including public figures) or copyrighted characters.
   - Avoid copyrighted music and avoid exact trademark/logos if policy disallows them; use brand-safe wording.
   - Keep content suitable for general audiences.
4) Output only JSON (no Markdown, no backticks).
5) Keep the **Context** lines inside the prompt text (they're for the AI, not visible).
6) Make the writing specific and cinematic; describe camera, lighting, motion, and subject focus succinctly.

Below is an **EXAMPLE (verbatim)** of exactly how to structure prompts with context and continuity:

Example:
Base prompt: "Intro video for the iPhone 19"
Generation length: 6 seconds each
Total generations: 3

Clearly defined prompts with maximum continuity and context:

### Generation 1:

<prompt>
First shot introducing the new iPhone 19. Initially, the screen is completely dark. The phone, positioned vertically and facing directly forward, emerges slowly and dramatically out of darkness, gradually illuminated from the center of the screen outward, showcasing a vibrant, colorful, dynamic wallpaper on its edge-to-edge glass display. The style is futuristic, sleek, and premium, appropriate for an official Apple product reveal.
<prompt>

---

### Generation 2:

<prompt>
Context (not visible in video, only for AI guidance):

* You are creating the second part of an official intro video for Apple's new iPhone 19.
* The previous 6-second scene ended with the phone facing directly forward, clearly displaying its vibrant front screen and colorful wallpaper.

Prompt: Second shot begins exactly from the final frame of the previous scene, showing the front of the iPhone 19 with its vibrant, colorful display clearly visible. Now, smoothly rotate the phone horizontally, turning it from the front to reveal the back side. Focus specifically on the advanced triple-lens camera module, clearly highlighting its premium materials, reflective metallic surfaces, and detailed lenses. Maintain consistent dramatic lighting, sleek visual style, and luxurious feel matching the official Apple product introduction theme.
</prompt>

---

### Generation 3:

<prompt>
Context (not visible in video, only for AI guidance):

* You are creating the third and final part of an official intro video for Apple's new iPhone 19.
* The previous 6-second scene ended clearly showing the back of the iPhone 19, focusing specifically on its advanced triple-lens camera module.

Prompt: Final shot begins exactly from the final frame of the previous scene, clearly displaying the back side of the iPhone 19, with special emphasis on the triple-lens camera module. Now, have a user's hand gently pick up the phone, naturally rotating it from the back to the front and bringing it upward toward their face. Clearly show the phone smoothly and quickly unlocking via Face ID recognition, transitioning immediately to a vibrant home screen filled with updated app icons. Finish the scene by subtly fading the home screen into the iconic Apple logo. Keep the visual style consistent, premium, and elegant, suitable for an official Apple product launch.
</prompt>

--

Notice how we broke up the initial prompt into multiple prompts that provide context and continuity so this all works seamlessly.
""".strip()


def guess_mime(path: Path) -> str:
    t = mimetypes.guess_type(str(path))[0]
    return t or "application/octet-stream"


def plan_prompts_with_ai(base_prompt: str, seconds_per_segment: int, num_generations: int):
    """Use AI to plan video segments."""
    user_input = f"""
BASE PROMPT: {base_prompt}

GENERATION LENGTH (seconds): {seconds_per_segment}
TOTAL GENERATIONS: {num_generations}

Return exactly {num_generations} segments.
""".strip()

    try:
        resp = client.chat.completions.create(
            model=PLANNER_MODEL,
            messages=[
                {"role": "system", "content": PLANNER_SYSTEM_INSTRUCTIONS},
                {"role": "user", "content": user_input}
            ],
            temperature=0.7
        )

        text = resp.choices[0].message.content

        # Extract JSON from response
        m = re.search(r'\{[\s\S]*\}', text)
        if not m:
            raise ValueError("Planner did not return JSON")

        data = json.loads(m.group(0))
        segments = data.get("segments", [])

        # Validate and enforce
        if len(segments) != num_generations:
            segments = segments[:num_generations]

        for seg in segments:
            seg["seconds"] = int(seconds_per_segment)

        return segments

    except Exception as e:
        raise Exception(f"Planning failed: {str(e)}")


def create_sora_video(prompt: str, size: str, seconds: int, model: str, input_reference: Optional[Path]):
    """Create a Sora video generation job."""
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}

    files = {
        "model": (None, model),
        "prompt": (None, prompt),
        "seconds": (None, str(seconds)),
    }

    if size:
        files["size"] = (None, size)

    if input_reference and input_reference.exists():
        mime = guess_mime(input_reference)
        files["input_reference"] = (
            input_reference.name,
            open(input_reference, "rb"),
            mime
        )

    r = requests.post(f"{API_BASE}/videos", headers=headers, files=files, timeout=300)

    if r.status_code >= 400:
        raise Exception(f"Sora API error: {r.status_code} - {r.text}")

    return r.json()


def retrieve_sora_video(video_id: str):
    """Retrieve video generation status."""
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    r = requests.get(f"{API_BASE}/videos/{video_id}", headers=headers, timeout=60)

    if r.status_code >= 400:
        raise Exception(f"Retrieve failed: {r.status_code} - {r.text}")

    return r.json()


def download_video_content(video_id: str, out_path: Path):
    """Download completed video."""
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}

    with requests.get(
        f"{API_BASE}/videos/{video_id}/content",
        headers=headers,
        params={"variant": "video"},
        stream=True,
        timeout=600,
    ) as r:
        if r.status_code >= 400:
            raise Exception(f"Download failed: {r.status_code}")

        with open(out_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

    return out_path


def poll_until_complete(job: dict):
    """Poll Sora API until video is complete."""
    video = job
    vid = video["id"]

    while video.get("status") in ("queued", "in_progress"):
        time.sleep(POLL_INTERVAL_SEC)
        video = retrieve_sora_video(vid)

    if video.get("status") != "completed":
        msg = (video.get("error") or {}).get("message", f"Job {vid} failed")
        raise Exception(msg)

    return video


def extract_last_frame(video_path: Path, out_image_path: Path) -> Path:
    """Extract the last frame from a video for continuity."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise Exception(f"Failed to open {video_path}")

    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    success, frame = False, None

    if total > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, total - 1)
        success, frame = cap.read()

    if not success or frame is None:
        cap.release()
        cap = cv2.VideoCapture(str(video_path))
        while True:
            ret, f = cap.read()
            if not ret:
                break
            frame = f
            success = True

    cap.release()

    if not success or frame is None:
        raise Exception(f"Could not read last frame from {video_path}")

    out_image_path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(out_image_path), frame)
    if not ok:
        raise Exception(f"Failed to write {out_image_path}")

    return out_image_path


def concatenate_segments(segment_paths: List[Path], out_path: Path) -> Path:
    """Concatenate video segments into final video."""
    clips = [VideoFileClip(str(p)) for p in segment_paths]
    target_fps = clips[0].fps or 24

    result = concatenate_videoclips(clips, method="compose")
    result.write_videofile(
        str(out_path),
        codec="libx264",
        audio_codec="aac",
        fps=target_fps,
        preset="medium",
        threads=0
    )

    for c in clips:
        c.close()

    return out_path


def generate_extended_video(video_id: int, db: Session):
    """
    Main function to generate extended video.
    This runs in background and updates the database.
    """
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        return

    try:
        # Update status
        video.status = "processing"
        video.progress = 5
        db.commit()

        # Create output directory for this video
        video_dir = UPLOAD_DIR / f"video_{video_id}"
        video_dir.mkdir(exist_ok=True)

        # Step 1: Plan prompts with AI
        segments_plan = plan_prompts_with_ai(
            video.base_prompt,
            video.seconds_per_segment,
            video.num_generations
        )

        video.segments_plan = segments_plan
        video.progress = 10
        db.commit()

        # Step 2: Generate each segment
        input_ref = None
        segment_paths = []
        progress_per_segment = 80 / video.num_generations

        for i, seg in enumerate(segments_plan, start=1):
            secs = int(seg["seconds"])
            prompt = seg["prompt"]

            # Create video job
            job = create_sora_video(
                prompt=prompt,
                size=SIZE,
                seconds=secs,
                model=SORA_MODEL,
                input_reference=input_ref
            )

            # Poll until complete
            completed = poll_until_complete(job)

            # Download segment
            seg_path = video_dir / f"segment_{i:02d}.mp4"
            download_video_content(completed["id"], seg_path)
            segment_paths.append(str(seg_path))

            # Extract last frame for next segment
            frame_path = video_dir / f"segment_{i:02d}_last.jpg"
            extract_last_frame(seg_path, frame_path)
            input_ref = frame_path

            # Update progress
            video.progress = 10 + int(i * progress_per_segment)
            video.segment_paths = segment_paths
            db.commit()

        # Step 3: Concatenate segments
        video.progress = 90
        db.commit()

        final_path = video_dir / "combined.mp4"
        concatenate_segments([Path(p) for p in segment_paths], final_path)

        # Update video record
        video.status = "completed"
        video.progress = 100
        video.video_path = str(final_path)
        video.completed_at = datetime.utcnow()
        db.commit()

    except Exception as e:
        video.status = "failed"
        video.error_message = str(e)
        db.commit()
        raise
