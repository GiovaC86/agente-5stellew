"""Modulo 2: Cervello Editoriale Virale (Zero Token Claude Pro).
Usa le regole distillate dalle skill di curro-os (rules_5stellew.json) tramite
Gemini API (o DeepSeek/OpenAI-compatible) per scegliere il taglio migliore,
abbinare eventualmente una clip di Giovanni Curro (formato Combo) e scrivere copy + card dati.
"""
import json
import logging
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger("5stellew.brain")


RETRY_DELAYS_SEC = (10, 20, 40)


class GeminiError(RuntimeError):
    def __init__(self, message: str, temporary: bool):
        super().__init__(message)
        self.temporary = temporary


class EditorialBrain:
    def __init__(self, rules_path: Path, config: dict):
        self.rules = json.loads(rules_path.read_text(encoding="utf-8"))
        self.ai_cfg = config.get("ai_brain", {})

    def select_viral_cut(
        self,
        video_meta: Dict,
        timed_words: List[Dict],
        curro_archive: List[Dict],
    ) -> Dict:
        """Analizza la trascrizione con timestamp e restituisce il piano di montaggio JSON."""
        compact_transcript = self._build_sentence_chunks(timed_words)

        system_prompt = (
            "Sei il Direttore Editoriale e Spin Doctor della pagina politica '5 Stelle W'. "
            "Rispetta rigorosamente queste regole distillate:\n"
            + json.dumps(self.rules, ensure_ascii=False, indent=2)
        )

        user_prompt = f"""
VIDEO SORGENTE:
- Autore: {video_meta['source_name']} (ruolo: {video_meta['role']})
- Titolo: {video_meta['title']}
- Durata totale: {video_meta['duration']}s
- Outlier Ratio: {video_meta['outlier_ratio']}x rispetto alla media canale

ARCHIVIO CLIP GIOVANNI CURRO DISPONIBILI PER FORMATO COMBO/CONTROCAMPO:
{json.dumps(curro_archive, ensure_ascii=False)}

TRASCRIZIONE CON TIMESTAMP (secondi):
{compact_transcript}

ISTRUZIONI:
1. Individua il singolo segmento piu potente e autonomo:
   - Se abbini una clip di Giovanni Curro dall'archivio (consigliato quando il tema economico/fiscale combacia!), scegli un attacco di Conte/M5S di 12-24 secondi (`mode: "combo"`) e indica `matched_curro_clip_id`.
   - Se non c'e match diretto nell'archivio o il video sorgente E' gia di Giovanni Curro, scegli un taglio completo di 38-65 secondi (`mode: "single"`).
2. Il secondo `start_sec` deve cadere esattamente sull'inizio di una frase d'urto (niente saluti o premesse lente).
3. Estrai fino a 2 `callouts` numerici o fattuali SOLO se pronunciati esplicitamente nel testo.
4. Genera il `banner` iniziale (kicker + title max 7 parole + highlight keyword) e le caption native per tutte le piattaforme.

Rispondi ESCLUSIVAMENTE con un oggetto JSON valido con questa struttura:
{{
  "viral_score": 86,
  "mode": "combo" | "single",
  "start_sec": 42.4,
  "end_sec": 61.8,
  "matched_curro_clip_id": null,
  "curro_trim_start": 0.0,
  "curro_trim_end": 42.0,
  "banner": {{
    "kicker": "AULA / CONTI VERI",
    "title": "Tasse record altro che tagli",
    "highlight": "record",
    "source": "Fonte: {video_meta['source_name']}"
  }},
  "speaker_tag": "{video_meta['source_name']}",
  "keywords_to_highlight": ["miliardi", "tasse", "ceto", "medio"],
  "callouts": [
    {{
      "at_relative_sec": 8.5,
      "dur": 3.2,
      "prefix": "",
      "text": "38,5%",
      "suffix": "",
      "label": "Pressione fiscale reale nei dati ufficiali",
      "source": "Fonte citata nell'intervento"
    }}
  ],
  "captions": {{
    "facebook": "...",
    "instagram": "...",
    "tiktok": "...",
    "youtube_title": "...",
    "youtube_desc": "...",
    "x": "..."
  }}
}}
"""
        provider = self.ai_cfg.get("provider", "gemini")
        if provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt)
        return self._call_openai_compatible(system_prompt, user_prompt)

    def _build_sentence_chunks(self, words: List[Dict], window_words: int = 16) -> str:
        lines = []
        for i in range(0, len(words), window_words):
            chunk = words[i : i + window_words]
            if not chunk:
                continue
            t0 = round(chunk[0]["start"], 2)
            t1 = round(chunk[-1]["end"], 2)
            txt = " ".join(w["text"] for w in chunk)
            lines.append(f"[{t0}s - {t1}s] {txt}")
        return "\n".join(lines[:350])

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> Dict:
        """Riprova sui sovraccarichi temporanei, poi passa al modello di riserva."""
        models = [self.ai_cfg.get("model", "gemini-3.5-flash-lite"), self.ai_cfg.get("fallback_model")]
        last_error = None
        for model in filter(None, models):
            for delay in (*RETRY_DELAYS_SEC, None):
                try:
                    return self._call_gemini_once(model, system_prompt, user_prompt)
                except GeminiError as exc:
                    if not exc.temporary:
                        raise
                    last_error = exc
                    logger.warning("%s", exc)
                    if delay:
                        time.sleep(delay)
        raise last_error

    def _call_gemini_once(self, model: str, system_prompt: str, user_prompt: str) -> Dict:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8"))["error"]["message"]
            except (ValueError, KeyError, TypeError):
                detail = "nessun dettaglio"
            if api_key:
                detail = detail.replace(api_key, "***")
            raise GeminiError(
                f"Gemini ({model}) HTTP {exc.code}: {detail}",
                temporary=exc.code == 429 or exc.code >= 500,
            ) from None
        raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(raw_text)

    def _call_openai_compatible(self, system_prompt: str, user_prompt: str) -> Dict:
        api_key = os.environ.get("LLM_API_KEY", "")
        base_url = self.ai_cfg.get("openai_base_url", "https://api.deepseek.com/v1").rstrip("/")
        model = self.ai_cfg.get("model", "deepseek-chat")
        payload = {
            "model": model,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return json.loads(body["choices"][0]["message"]["content"])
