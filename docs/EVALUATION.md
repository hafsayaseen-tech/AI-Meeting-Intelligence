# Evaluation plan

Run tests for each actual audio scenario below; do not mark as passed until evaluated. Obtain consent and avoid sensitive recordings.

| Scenario | Inputs | Measure |
|---|---|---|
| Short meeting | 5–10 min | Successful output, time, WER |
| Long meeting | 30–60 min | Memory, runtime, status, completeness |
| Multi-speaker | 3+ people | Diarization error rate and label consistency |
| Accents | Varied speakers | WER and missing words |
| Overlap | Interruptions | Incorrect speaker assignment |
| Noise | Low-quality recording | Failure handling and uncertainty |
| No decisions/actions | Casual discussion | False positives; missing fields remain unspecified |
| Explicit tasks | Known owners/deadlines | Precision/recall and attribution accuracy |

For WER use (substitutions + deletions + insertions) / reference words. For extraction, compare outputs with manually annotated transcript: precision = correct / predicted; recall = correct / expected. Review evidence timestamps and owners/deadlines. Measure actual processing time and any AI provider cost per recording.

## Learning checklist
1. Explain user/meeting table relationship and foreign keys.
2. Explain hashing versus encryption and JWT expiration.
3. Explain request lifecycle vs background job.
4. Explain speech recognition vs diarization.
5. Explain evidence checking and false classifications.
6. Demonstrate search and PDF export.
7. Record real evaluation metrics and limitations.
8. Deploy staging and test it before final presentation.
