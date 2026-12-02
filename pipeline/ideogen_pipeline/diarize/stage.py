"""Diarization stage: CAM++ embeddings over ASR speech windows → speaker
turns → word-level speaker labels merged back into the transcript."""

from __future__ import annotations

import numpy as np

from ..artifact_paths import source_artifact
from ..jobs.queue import Stage, StageContext, StageError
from ..models import registry, specs


class DiarizeStage(Stage):
    name = "diarize"
    schema_version = 2  # v2: refined affinity (v1 collapsed real two-host audio to one speaker)

    def run(self, ctx: StageContext) -> dict:
        prior = ctx.prior or {}
        ingest, asr = prior.get("ingest"), prior.get("asr")
        if not ingest or not asr:
            raise StageError("Diarization needs ingest + asr outputs.")
        audio_path = source_artifact(ctx.job_dir, ingest.get("audio_path") or "audio16k.wav")
        if audio_path is None:
            raise StageError("Analysis audio missing — re-run ingest.")

        import torch

        from . import campplus, cluster

        ctx.emit(-1, "Loading speaker model…")
        ckpt = registry.ensure(specs.CAMPPLUS, lambda f, m: ctx.emit(f * 0.2, m))
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = campplus.load_model(str(ckpt), device)

        import librosa

        y16k, _ = librosa.load(str(audio_path), sr=16000, mono=True)
        duration = len(y16k) / 16000.0

        segments = asr["segments"]
        windows = campplus.speech_windows(segments, duration)
        if not windows:
            return {"speakers": 0, "turns": [], "segments": segments, "device": str(device)}

        # Mid-stage cache: embedding an hour of speech costs real minutes and
        # the stage checkpoint only lands at the end — a crash after embedding
        # shouldn't re-pay it.
        cache_path = ctx.job_dir / "diar_embeddings.npy"
        embeddings = None
        if cache_path.exists():
            cached = np.load(cache_path)
            if len(cached) == len(windows):
                embeddings = cached
                ctx.emit(0.8, "Embeddings cached")
        if embeddings is None:
            ctx.emit(0.25, f"Embedding {len(windows)} speech windows…")
            embeddings = campplus.embed_windows(
                model, y16k, windows, device,
                progress=lambda f: ctx.emit(0.25 + f * 0.55, "Embedding speech…"),
            )
            np.save(cache_path, embeddings)

        del model
        import gc
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        ctx.emit(0.85, "Clustering speakers…")
        labels = cluster.cluster_windows(embeddings)
        turns = cluster.build_turns(windows, labels)
        cluster.assign_words(segments, turns)

        speakers = int(len(np.unique(labels))) if len(labels) else 0
        return {
            "speakers": speakers,
            "device": str(device),
            "turns": turns,
            "segments": segments,  # transcript enriched with word/segment speakers
        }
