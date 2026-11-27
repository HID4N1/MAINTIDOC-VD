# Voice Interface Feature Specification

## Goal

Let a user ask MaintiDoc a question by speaking and optionally listen to the answer, while keeping the existing multimodal RAG and Qwen generation pipeline unchanged.

## User flow

1. The user records a question in the Streamlit app.
2. Local speech-to-text transcribes the recording. The detected language is shown.
3. The user can correct the transcript in the existing question field.
4. The corrected text follows the same Qdrant retrieval, image/text fusion, and Qwen answer-generation flow as a typed question.
5. When voice replies are enabled, the app synthesizes speech from the answer text and plays it in the app.

Typing remains available. Voice input is optional.

## Scope and design

- **Speech recognition:** use `faster-whisper` with the multilingual `small` Whisper model on CPU using int8. Detect the spoken language automatically.
- **Speech synthesis:** use Kokoro with its French pipeline and `ff_siwis` voice for the French-first interface.
- Whisper is used for speech-to-text only; Kokoro is the separate text-to-speech component.
- Cache loaded speech models for the Streamlit session/runtime rather than reloading them for each question.
- Keep transcription and synthesis local. Do not send microphone recordings to Qdrant or Ollama.
- Send only the edited transcript as the question to the existing RAG pipeline.
- Speak only the generated answer text. Do not read citations, evidence, uncertainty notices, or interface labels aloud.
- Keep voice replies optional and independently switchable.
- Do not change Qwen, prompts, retrieval, Qdrant collections, or citation behavior as part of this feature.

## Error behavior

- Empty or unrecognized recordings must not replace the current question.
- A transcription failure must leave typed-question use available and show an actionable error.
- A TTS failure must leave the generated text answer and citations visible and report that audio could not be generated.
- Speech dependencies and model downloads should be lazy: text-only use should not load Whisper or Kokoro.

## Dependencies and runtime

- Python packages: `faster-whisper`, `kokoro`, and `soundfile`.
- Streamlit must provide `st.audio_input` (version 1.41 or later).
- Kokoro's French voice may require eSpeak NG to be installed on Windows.
- The first use may download the Whisper and Kokoro model assets.

## Acceptance criteria

1. A user can record a French question and obtain an editable transcript.
2. The edited transcript is the question used for the normal RAG search and Qwen response.
3. A typed question still works without loading speech models.
4. With voice replies enabled, the answer text is playable as audio.
5. With voice replies disabled, no TTS model is loaded and the text response still works.
6. Invalid/empty audio, transcription failures, and TTS failures are reported without hiding the text-based workflow or answer.
7. Qwen generation, retrieval, evidence selection, and citation validation remain unchanged.

## Out of scope

- Continuous/streaming conversation, wake-word detection, and hands-free turn-taking.
- Voice cloning, custom voice training, or remote speech APIs.
- Changes to the RAG model or its retrieval/generation pipeline.
