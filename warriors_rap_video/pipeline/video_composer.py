"""Step 5: Compose final vertical video with music, images, and lyrics."""

from __future__ import annotations

import os
from pathlib import Path

import librosa
import numpy as np
from moviepy import (
    AudioFileClip,
    ColorClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    VideoFileClip,
    concatenate_videoclips,
)
from PIL import Image

from config import (
    FONT_PATH,
    OUTPUT_DIR,
    VIDEO_CODEC,
    VIDEO_FPS,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from pipeline.media_collector import MediaAssets
from pipeline.rap_generator import RapLyrics


def _detect_beats(audio_path: str) -> np.ndarray:
    """Detect beat timestamps in audio using librosa."""
    y, sr = librosa.load(audio_path, sr=22050)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    return beat_times


def _apply_ken_burns(image_path: str, duration: float, direction: str = "zoom_in") -> VideoFileClip:
    """Create a Ken Burns (slow zoom + pan) effect on a still image."""
    img_clip = ImageClip(image_path).with_duration(duration)

    if direction == "zoom_in":
        # Slow zoom in from 1.0x to 1.15x
        def zoom_effect(get_frame, t):
            frame = get_frame(t)
            h, w = frame.shape[:2]
            zoom = 1.0 + 0.15 * (t / duration)
            new_h, new_w = int(h / zoom), int(w / zoom)
            y_start = (h - new_h) // 2
            x_start = (w - new_w) // 2
            cropped = frame[y_start:y_start + new_h, x_start:x_start + new_w]
            # Resize back using PIL
            pil_img = Image.fromarray(cropped)
            pil_img = pil_img.resize((w, h), Image.LANCZOS)
            return np.array(pil_img)

        return img_clip.transform(zoom_effect)
    else:
        # Slow zoom out from 1.15x to 1.0x
        def zoom_out_effect(get_frame, t):
            frame = get_frame(t)
            h, w = frame.shape[:2]
            zoom = 1.15 - 0.15 * (t / duration)
            new_h, new_w = int(h / zoom), int(w / zoom)
            y_start = (h - new_h) // 2
            x_start = (w - new_w) // 2
            cropped = frame[y_start:y_start + new_h, x_start:x_start + new_w]
            pil_img = Image.fromarray(cropped)
            pil_img = pil_img.resize((w, h), Image.LANCZOS)
            return np.array(pil_img)

        return img_clip.transform(zoom_out_effect)


def _create_lyrics_clips(lyrics: RapLyrics, beat_times: np.ndarray, total_duration: float) -> list:
    """Create text clips for lyrics, timed to beats."""
    lines = lyrics.lyrics_lines
    if not lines:
        return []

    # Use a fallback font if custom font doesn't exist
    font = FONT_PATH if os.path.exists(FONT_PATH) else None
    font_kwargs = {"font": font} if font else {}

    clips = []
    # Distribute lyrics lines evenly across the song duration
    # Each line shows for ~2-4 beats
    beats_per_line = max(2, len(beat_times) // max(len(lines), 1))

    for i, line in enumerate(lines):
        start_beat_idx = i * beats_per_line
        end_beat_idx = min(start_beat_idx + beats_per_line, len(beat_times) - 1)

        if start_beat_idx >= len(beat_times):
            break

        start_time = beat_times[start_beat_idx]
        end_time = beat_times[end_beat_idx] if end_beat_idx < len(beat_times) else total_duration

        line_duration = end_time - start_time
        if line_duration <= 0:
            continue

        txt_clip = (
            TextClip(
                text=line,
                font_size=42,
                color="white",
                stroke_color="black",
                stroke_width=2,
                size=(VIDEO_WIDTH - 80, None),
                method="caption",
                **font_kwargs,
            )
            .with_start(start_time)
            .with_duration(line_duration)
            .with_position(("center", VIDEO_HEIGHT - 300))
        )
        clips.append(txt_clip)

    return clips


def _create_visual_sequence(
    media: MediaAssets, beat_times: np.ndarray, total_duration: float
) -> list:
    """Create a sequence of image/video clips synced to beats."""
    all_media = media.images + media.videos
    if not all_media:
        # Fallback: solid color background
        bg = ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(15, 23, 42))
        return [bg.with_duration(total_duration)]

    clips = []
    # Switch media every 4 beats (or available media count)
    beats_per_clip = max(4, len(beat_times) // max(len(all_media), 1))

    for i, media_path in enumerate(all_media):
        start_idx = i * beats_per_clip
        end_idx = min(start_idx + beats_per_clip, len(beat_times) - 1)

        if start_idx >= len(beat_times):
            break

        start_time = beat_times[start_idx]
        end_time = beat_times[end_idx] if end_idx < len(beat_times) else total_duration
        clip_duration = end_time - start_time

        if clip_duration <= 0:
            continue

        if media_path.endswith((".mp4", ".mov", ".avi")):
            try:
                v_clip = VideoFileClip(media_path)
                # Resize to fit vertical format
                v_clip = v_clip.resized(height=VIDEO_HEIGHT)
                if v_clip.duration > clip_duration:
                    v_clip = v_clip.subclipped(0, clip_duration)
                else:
                    v_clip = v_clip.with_duration(clip_duration)
                clips.append(v_clip.with_start(start_time))
            except Exception as e:
                print(f"  Failed to load video {media_path}: {e}")
        else:
            # Image with Ken Burns effect
            direction = "zoom_in" if i % 2 == 0 else "zoom_out"
            img_clip = _apply_ken_burns(media_path, clip_duration, direction)
            clips.append(img_clip.with_start(start_time))

    # Fill any gaps with the last available clip or background
    if not clips:
        bg = ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(15, 23, 42))
        return [bg.with_duration(total_duration)]

    return clips


def compose_video(
    audio_path: str,
    media: MediaAssets,
    lyrics: RapLyrics,
    output_filename: str | None = None,
) -> str:
    """Compose the final video with music, visuals, and lyrics."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Load audio
    audio = AudioFileClip(audio_path)
    total_duration = audio.duration

    # Detect beats
    print("Detecting beats in audio...")
    beat_times = _detect_beats(audio_path)
    print(f"  Found {len(beat_times)} beats")

    # Create visual sequence
    print("Creating visual sequence...")
    visual_clips = _create_visual_sequence(media, beat_times, total_duration)

    # Create lyrics overlay
    print("Creating lyrics overlay...")
    lyrics_clips = _create_lyrics_clips(lyrics, beat_times, total_duration)

    # Background
    bg = ColorClip(
        size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(15, 23, 42)
    ).with_duration(total_duration)

    # Composite all layers
    all_clips = [bg] + visual_clips + lyrics_clips
    final = CompositeVideoClip(all_clips, size=(VIDEO_WIDTH, VIDEO_HEIGHT))
    final = final.with_duration(total_duration)
    final = final.with_audio(audio)

    # Export
    if output_filename is None:
        safe_title = "".join(c if c.isalnum() or c in "-_ " else "" for c in lyrics.title)[:50]
        output_filename = f"{safe_title}_video.mp4"

    output_path = os.path.join(OUTPUT_DIR, output_filename)

    print(f"Rendering video to {output_path}...")
    final.write_videofile(
        output_path,
        fps=VIDEO_FPS,
        codec=VIDEO_CODEC,
        audio_codec="aac",
        threads=4,
        preset="medium",
    )

    # Cleanup
    audio.close()
    final.close()

    print(f"Video saved: {output_path}")
    return output_path
