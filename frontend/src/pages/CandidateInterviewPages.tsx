import { useEffect, useRef, useState, type ChangeEvent } from 'react'

type VoiceResult = { isFinal: boolean; 0: { transcript: string } }
type VoiceRecognitionEvent = Event & { results: ArrayLike<VoiceResult> }
type VoiceRecognitionErrorEvent = Event & { error: string }
type VoiceRecognition = {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((event: VoiceRecognitionEvent) => void) | null
  onerror: ((event: VoiceRecognitionErrorEvent) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}
type VoiceRecognitionWindow = Window & {
  SpeechRecognition?: new () => VoiceRecognition
  webkitSpeechRecognition?: new () => VoiceRecognition
}

type QuestionSpeechState = 'idle' | 'speaking' | 'paused'

function preferredEnglishVoice(voices: SpeechSynthesisVoice[], language: string) {
  const normalizedLanguage = language.toLowerCase().replace('_', '-')
  const matchingVoices = voices.filter((voice) => voice.lang.toLowerCase().replace('_', '-') === normalizedLanguage)
  const englishVoices = matchingVoices.length
    ? matchingVoices
    : voices.filter((voice) => voice.lang.toLowerCase().startsWith('en-'))
  const maleIndianVoice = englishVoices.find((voice) =>
    /\b(male|ravi|prabhat|hemant|arjun|amit|neel)\b/i.test(voice.name),
  )

  return maleIndianVoice ?? englishVoices[0] ?? null
}

type CodingLanguage = 'python' | 'javascript'

export type CandidateFluencyEstimate = {
  score: number
  wordsPerMinute: number
  fillerWords: number
  wordCount: number
}

function estimateSpeakingFluency(transcript: string, durationMs: number): CandidateFluencyEstimate | null {
  const words = transcript.match(/[\p{L}\p{N}']+/gu) ?? []
  if (words.length < 25 || durationMs < 15_000) return null

  const normalized = transcript.toLowerCase()
  const fillerWords = (normalized.match(/\b(um|uh|erm|er|hmm)\b/g) ?? []).length
  const wordsPerMinute = Math.round(words.length / (durationMs / 60_000))
  const pacePenalty = wordsPerMinute < 100
    ? (100 - wordsPerMinute) * 0.55
    : wordsPerMinute > 165
      ? (wordsPerMinute - 165) * 0.45
      : 0
  const fillerPenalty = Math.min(24, (fillerWords / words.length) * 100 * 3)
  const score = Math.max(0, Math.min(100, Math.round(100 - pacePenalty - fillerPenalty)))

  return { score, wordsPerMinute, fillerWords, wordCount: words.length }
}

type CandidateQuestionPageProps = {
  question: string
  stage: string
  codingLanguage: CodingLanguage
  sourceCode: string
  answeredText: string
  savingAnswer: boolean
  answerEvaluated: boolean
  isRunningCode: boolean
  codingExecutionStatus: string
  codingOutput: string
  pendingCodeAnswer: string
  onCodingLanguageChange: (language: CodingLanguage) => void
  onSourceCodeChange: (code: string) => void
  onAnswerChange: (answer: string) => void
  onFluencyEstimateChange: (estimate: CandidateFluencyEstimate | null) => void
  onRetryEvaluation: () => void
  onCheckCodeResult: () => void
  onRunCode: () => void
  onSubmitAnswer: () => void
}

type CandidateFeedbackPageProps = {
  question: string
  stage: string
  answer: string
  sourceCode: string
  isClosing: boolean
  isCompleting: boolean
  isGenerating: boolean
  onComplete: () => void
  onContinue: () => void
  fluencyEstimate: CandidateFluencyEstimate | null
  evaluation: {
    score: number
    feedback: string
    relevance_score: number | null
    evidence_score: number | null
    completeness_score: number | null
  } | null
}

export function CandidateQuestionPage({
  question,
  stage,
  codingLanguage,
  sourceCode,
  answeredText,
  savingAnswer,
  answerEvaluated,
  isRunningCode,
  codingExecutionStatus,
  codingOutput,
  pendingCodeAnswer,
  onCodingLanguageChange,
  onSourceCodeChange,
  onAnswerChange,
  onFluencyEstimateChange,
  onRetryEvaluation,
  onCheckCodeResult,
  onRunCode,
  onSubmitAnswer,
}: CandidateQuestionPageProps) {
  const isCodingQuestion = stage === 'CODING'
  const [voiceLanguage, setVoiceLanguage] = useState('en-IN')
  const [speechRate, setSpeechRate] = useState(1)
  const [availableSpeechVoices, setAvailableSpeechVoices] = useState<SpeechSynthesisVoice[]>([])
  const [selectedSpeechVoiceURI, setSelectedSpeechVoiceURI] = useState('')
  const voiceScope = `${stage}:${question}`
  const [questionSpeech, setQuestionSpeech] = useState({ scope: '', state: 'idle' as QuestionSpeechState })
  const questionSpeechState = questionSpeech.scope === voiceScope ? questionSpeech.state : 'idle'
  const [listeningScope, setListeningScope] = useState('')
  const [voiceMessage, setVoiceMessage] = useState({ scope: '', text: '' })
  const recognitionRef = useRef<VoiceRecognition | null>(null)
  const questionUtteranceRef = useRef<SpeechSynthesisUtterance | null>(null)
  const voiceBaseTextRef = useRef('')
  const spokenSegmentsRef = useRef<Array<{ transcript: string; durationMs: number }>>([])
  const englishSpeechVoices = availableSpeechVoices.filter((voice) => voice.lang.toLowerCase().startsWith('en-'))
  const selectedSpeechVoice = englishSpeechVoices.find((voice) => voice.voiceURI === selectedSpeechVoiceURI)
    ?? preferredEnglishVoice(englishSpeechVoices, voiceLanguage)
  const isListening = listeningScope === voiceScope && voiceScope !== ''
  const voiceStatus = voiceMessage.scope === voiceScope ? voiceMessage.text : ''
  const codeEntryDisabled = isRunningCode
    || codingExecutionStatus === 'RUNNING'
    || savingAnswer
    || answerEvaluated

  useEffect(() => () => {
    recognitionRef.current?.abort()
    window.speechSynthesis?.cancel()
  }, [])

  useEffect(() => {
    if (!('speechSynthesis' in window)) return

    const loadVoices = () => setAvailableSpeechVoices(window.speechSynthesis.getVoices())
    loadVoices()
    window.speechSynthesis.addEventListener('voiceschanged', loadVoices)
    return () => window.speechSynthesis.removeEventListener('voiceschanged', loadVoices)
  }, [])

  useEffect(() => {
    const activeRecognition = recognitionRef.current
    recognitionRef.current = null
    activeRecognition?.abort()
    window.speechSynthesis?.cancel()
    questionUtteranceRef.current = null
    spokenSegmentsRef.current = []
    onFluencyEstimateChange(null)
  }, [question, stage, onFluencyEstimateChange])

  function setVoiceStatus(text: string) {
    setVoiceMessage({ scope: voiceScope, text })
  }

  function toggleQuestionSpeech() {
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
      setVoiceStatus('Read-aloud is not available in this app. You can read the question above.')
      return
    }

    if (questionSpeechState === 'speaking') {
      window.speechSynthesis.pause()
      setQuestionSpeech({ scope: voiceScope, state: 'paused' })
      setVoiceStatus('Question paused. Resume when you are ready.')
      return
    }

    if (questionSpeechState === 'paused') {
      window.speechSynthesis.resume()
      setQuestionSpeech({ scope: voiceScope, state: 'speaking' })
      setVoiceStatus('Reading the question aloud…')
      return
    }

    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(question)
    utterance.lang = selectedSpeechVoice?.lang ?? voiceLanguage
    utterance.rate = speechRate
    if (selectedSpeechVoice) utterance.voice = selectedSpeechVoice
    utterance.onend = () => {
      if (questionUtteranceRef.current !== utterance) return
      questionUtteranceRef.current = null
      setQuestionSpeech({ scope: voiceScope, state: 'idle' })
      setVoiceStatus('Question read aloud.')
    }
    utterance.onerror = () => {
      if (questionUtteranceRef.current !== utterance) return
      questionUtteranceRef.current = null
      setQuestionSpeech({ scope: voiceScope, state: 'idle' })
      setVoiceStatus('Could not read the question aloud. You can read it above.')
    }
    questionUtteranceRef.current = utterance
    setQuestionSpeech({ scope: voiceScope, state: 'speaking' })
    setVoiceStatus('Reading the question aloud…')
    window.speechSynthesis.speak(utterance)
  }

  function stopQuestionSpeech() {
    questionUtteranceRef.current = null
    window.speechSynthesis?.cancel()
    setQuestionSpeech({ scope: voiceScope, state: 'idle' })
    setVoiceStatus('Question audio stopped.')
  }

  function startVoiceAnswer() {
    const Recognition = (window as VoiceRecognitionWindow).SpeechRecognition
      ?? (window as VoiceRecognitionWindow).webkitSpeechRecognition
    if (!Recognition) {
      setVoiceStatus('Live speech transcription is not available in this app. You can type your answer instead.')
      return
    }

    if (questionUtteranceRef.current) {
      questionUtteranceRef.current = null
      window.speechSynthesis?.cancel()
      setQuestionSpeech({ scope: voiceScope, state: 'idle' })
    }

    try {
      const recognition = new Recognition()
      recognition.lang = voiceLanguage
      recognition.continuous = true
      recognition.interimResults = true
      let latestTranscript = ''
      const startedAt = Date.now()
      voiceBaseTextRef.current = answeredText.trim()
        ? `${answeredText.trim()}\n`
        : ''
      recognition.onresult = (event) => {
        latestTranscript = Array.from(event.results)
          .map((result) => result[0].transcript)
          .join(' ')
          .replace(/\s+/g, ' ')
          .trim()
        onAnswerChange(`${voiceBaseTextRef.current}${latestTranscript}`.slice(0, 20_000))
        const previousSpeech = spokenSegmentsRef.current
        const combinedTranscript = [...previousSpeech.map((segment) => segment.transcript), latestTranscript]
          .filter(Boolean)
          .join(' ')
        const combinedDuration = previousSpeech.reduce((total, segment) => total + segment.durationMs, 0)
          + (Date.now() - startedAt)
        onFluencyEstimateChange(estimateSpeakingFluency(combinedTranscript, combinedDuration))
      }
      recognition.onerror = (event) => {
        const message = event.error === 'not-allowed' || event.error === 'service-not-allowed'
          ? 'Microphone access was blocked. Allow it in Windows/app settings, or type your answer.'
          : event.error === 'no-speech'
            ? 'No speech was detected. Try again or type your answer.'
            : 'Speech transcription stopped. Your draft is still here; you can edit it or type more.'
        setVoiceStatus(message)
        setListeningScope('')
      }
      recognition.onend = () => {
        if (recognitionRef.current === recognition) {
          recognitionRef.current = null
          setListeningScope('')
          if (latestTranscript.trim()) {
            const durationMs = Math.max(0, Date.now() - startedAt)
            spokenSegmentsRef.current = [
              ...spokenSegmentsRef.current,
              { transcript: latestTranscript, durationMs },
            ]
            const combinedTranscript = spokenSegmentsRef.current
              .map((segment) => segment.transcript)
              .join(' ')
            const combinedDuration = spokenSegmentsRef.current
              .reduce((total, segment) => total + segment.durationMs, 0)
            const estimate = estimateSpeakingFluency(combinedTranscript, combinedDuration)
            onFluencyEstimateChange(estimate)
            if (!estimate) {
              setVoiceStatus('Speak at least 25 words over 15 seconds to see the optional fluency practice estimate.')
            }
          }
        }
      }
      recognitionRef.current = recognition
      setVoiceStatus('Listening… Stop when you are ready to review your transcript.')
      setListeningScope(voiceScope)
      recognition.start()
    } catch {
      recognitionRef.current = null
      setListeningScope('')
      setVoiceStatus('Could not start speech input. Check microphone access, or type your answer.')
    }
  }

  function stopVoiceAnswer() {
    recognitionRef.current?.stop()
    setListeningScope('')
    setVoiceStatus('Transcript ready. Review or edit it before submitting.')
  }

  return (
    <>
      <div className="question-context">
        <span>Take your time. Your answer is saved before feedback.</span>
      </div>
      <p className="question-text">{question}</p>

      {isCodingQuestion ? (
        <div className="answer-field">
          <label htmlFor="coding-language">Programming language</label>
          <select
            id="coding-language"
            value={codingLanguage}
            onChange={(event: ChangeEvent<HTMLSelectElement>) =>
              onCodingLanguageChange(event.currentTarget.value as CodingLanguage)
            }
            disabled={codeEntryDisabled}
          >
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
          </select>
          <p className="field-hint">
            Code runs on your device in a separate browser worker. Python’s runtime may take a moment to load the first time.
          </p>
          <label htmlFor="candidate-code">Your code</label>
          <textarea
            id="candidate-code"
            value={sourceCode}
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) =>
              onSourceCodeChange(event.currentTarget.value)
            }
            rows={12}
            maxLength={20_000}
            placeholder="Write your solution here..."
            disabled={codeEntryDisabled}
            spellCheck={false}
          />
          {codingExecutionStatus && (
            <p role="status">Execution: {codingExecutionStatus}</p>
          )}
          {codingOutput && (
            <pre className="resume-preview" aria-label="Code execution output">
              {codingOutput}
            </pre>
          )}
          {!answerEvaluated && pendingCodeAnswer && codingExecutionStatus === 'SUCCEEDED' ? (
            <button
              type="button"
              className="primary-button"
              onClick={onRetryEvaluation}
              disabled={savingAnswer || isRunningCode}
            >
              {savingAnswer ? 'Evaluating...' : 'Retry code evaluation'}
            </button>
          ) : !answerEvaluated && codingExecutionStatus === 'RUNNING' ? (
            <button
              type="button"
              className="primary-button"
              onClick={onCheckCodeResult}
              disabled={isRunningCode || savingAnswer}
            >
              {isRunningCode ? 'Checking...' : 'Check code result'}
            </button>
          ) : !answerEvaluated && (
            <button
              type="button"
              className="primary-button"
              onClick={onRunCode}
              disabled={isRunningCode || savingAnswer}
            >
              {isRunningCode ? 'Running...' : 'Run and submit code'}
            </button>
          )}
        </div>
      ) : (
        <div className="answer-field">
          <section className={`voice-practice${isListening ? ' is-listening' : ''}`} aria-labelledby="voice-practice-heading">
            <div className="voice-practice-heading-row">
              <button
                type="button"
                className={`voice-orb voice-orb-button${questionSpeechState !== 'idle' ? ' is-playing' : ''}`}
                onClick={toggleQuestionSpeech}
                disabled={savingAnswer || answerEvaluated || isListening}
                aria-label={questionSpeechState === 'speaking'
                  ? 'Pause question audio'
                  : questionSpeechState === 'paused'
                    ? 'Resume question audio'
                    : 'Read question aloud'}
                title={questionSpeechState === 'speaking'
                  ? 'Pause question audio'
                  : questionSpeechState === 'paused'
                    ? 'Resume question audio'
                    : 'Read question aloud'}
              >
                <span aria-hidden="true">{questionSpeechState === 'speaking' ? 'Ⅱ' : '▶'}</span>
              </button>
              <div>
                <h2 id="voice-practice-heading">Voice practice</h2>
                <p>Hear the question and speak your answer. The transcript appears below.</p>
              </div>
            </div>
            <div className="voice-practice-controls">
              <label htmlFor="voice-language">Speech language</label>
              <select
                id="voice-language"
                value={voiceLanguage}
                onChange={(event) => setVoiceLanguage(event.currentTarget.value)}
                disabled={isListening || savingAnswer || answerEvaluated}
              >
                <option value="en-IN">English (India)</option>
                <option value="en-US">English (United States)</option>
                <option value="en-GB">English (United Kingdom)</option>
              </select>
              {englishSpeechVoices.length > 0 && (
                <label htmlFor="spoken-voice">
                  Spoken voice
                  <select
                    id="spoken-voice"
                    value={selectedSpeechVoice?.voiceURI ?? ''}
                    onChange={(event) => setSelectedSpeechVoiceURI(event.currentTarget.value)}
                    disabled={questionSpeechState !== 'idle' || isListening || savingAnswer || answerEvaluated}
                  >
                    {englishSpeechVoices.map((voice) => (
                      <option key={voice.voiceURI} value={voice.voiceURI}>
                        {voice.name} ({voice.lang})
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label htmlFor="speech-rate">
                Playback speed
                <select
                  id="speech-rate"
                  value={speechRate}
                  onChange={(event) => setSpeechRate(Number(event.currentTarget.value))}
                  disabled={questionSpeechState !== 'idle' || isListening || savingAnswer || answerEvaluated}
                >
                  <option value={0.85}>0.85× · Slower</option>
                  <option value={1}>1× · Normal</option>
                  <option value={1.15}>1.15× · Faster</option>
                </select>
              </label>
              {questionSpeechState !== 'idle' && (
                <button type="button" className="secondary-button" onClick={stopQuestionSpeech}>
                  Stop audio
                </button>
              )}
              {isListening ? (
                <button type="button" className="secondary-button" onClick={stopVoiceAnswer}>
                  Stop listening
                </button>
              ) : (
                <button type="button" className="secondary-button" onClick={startVoiceAnswer} disabled={savingAnswer || answerEvaluated}>
                  Start voice answer
                </button>
              )}
            </div>
            {voiceStatus && <p className="voice-status" role="status" aria-live="polite">{voiceStatus}</p>}
            <p className="voice-privacy-note">
              Your browser may process speech to create the transcript. AURA does not record or save audio; review and edit the text before submitting.
            </p>
            <p className="voice-privacy-note">
              The optional fluency practice estimate needs at least 25 spoken words and 15 seconds. It uses pace and filler words only.
            </p>
          </section>
          <label htmlFor="candidate-answer">Your answer</label>
          <textarea
            id="candidate-answer"
            value={answeredText}
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) => {
              spokenSegmentsRef.current = []
              onFluencyEstimateChange(null)
              onAnswerChange(event.currentTarget.value)
            }}
            rows={6}
            maxLength={20_000}
            placeholder={isListening ? 'Your spoken answer will appear here…' : 'Type your answer here or use voice practice…'}
            disabled={savingAnswer || answerEvaluated || isListening}
          />
          {isListening && <p className="voice-live-caption" role="status">Listening. Your transcript appears in the answer box as you speak.</p>}
          {voiceStatus.startsWith('Transcript ready') && !isListening && !answeredText.trim() && (
            <p className="fluency-estimate-note" role="status">No transcript was captured. Try speaking again or type your answer.</p>
          )}
          {!answerEvaluated && (
            <button
              type="button"
              className="primary-button"
              onClick={onSubmitAnswer}
              disabled={savingAnswer}
            >
              {savingAnswer ? 'Saving...' : 'Submit answer'}
            </button>
          )}
        </div>
      )}
    </>
  )
}

export function CandidateAlreadyAnsweredPage({ onReview }: { onReview: () => void }) {
  return (
    <section className="feedback-page" aria-labelledby="already-answered-heading">
      <h2 id="already-answered-heading">This answer is already saved.</h2>
      <p>Review your response or continue without submitting it again.</p>
      <button type="button" className="primary-button" onClick={onReview}>
        Review response
      </button>
    </section>
  )
}

export function CandidateFeedbackPage({
  question,
  stage,
  answer,
  sourceCode,
  isClosing,
  isCompleting,
  isGenerating,
  fluencyEstimate,
  evaluation,
  onComplete,
  onContinue,
}: CandidateFeedbackPageProps) {
  return (
    <section className="feedback-page" aria-labelledby="feedback-heading">
      <h2 id="feedback-heading">Your answer is ready.</h2>
      <p>Your response has been evaluated and added to this interview.</p>
      <article className="answer-recap">
        <h3>Question</h3>
        <p>{question}</p>
        <h3>Your response</h3>
        <pre>{stage === 'CODING' ? sourceCode : answer}</pre>
      </article>
      {evaluation && (
        <section className="candidate-ai-feedback" aria-labelledby="candidate-ai-feedback-heading">
          <div className="candidate-ai-feedback-heading">
            <h3 id="candidate-ai-feedback-heading">AI practice feedback</h3>
            <strong>{evaluation.score}<small>/10</small></strong>
          </div>
          {evaluation.relevance_score !== null
            && evaluation.evidence_score !== null
            && evaluation.completeness_score !== null && (
              <div className="candidate-rubric" aria-label="Answer score breakdown">
                <div className="candidate-rubric-item">
                  <span>Relevance</span>
                  <strong>{evaluation.relevance_score}<small>/10</small></strong>
                </div>
                <div className="candidate-rubric-item">
                  <span>Evidence &amp; reasoning</span>
                  <strong>{evaluation.evidence_score}<small>/10</small></strong>
                </div>
                <div className="candidate-rubric-item">
                  <span>Completeness</span>
                  <strong>{evaluation.completeness_score}<small>/10</small></strong>
                </div>
              </div>
            )}
          <p>{evaluation.feedback}</p>
          <small>Practice guidance based on answer content only. It does not assess accent or fluency and is not a hiring decision.</small>
        </section>
      )}
      {fluencyEstimate && (
        <section className="fluency-estimate" aria-labelledby="fluency-estimate-heading">
          <div className="fluency-estimate-score">
            <span id="fluency-estimate-heading">English speaking fluency estimate</span>
            <strong>{fluencyEstimate.score}<small>/100</small></strong>
          </div>
          <p>
            {fluencyEstimate.wordsPerMinute} words per minute · {fluencyEstimate.fillerWords} filler words · {fluencyEstimate.wordCount} words analyzed
          </p>
          <small>
            A private practice estimate from your transcript and speaking time. It does not assess accent or pronunciation and is not part of your interview score.
          </small>
        </section>
      )}
      {isClosing ? (
        <button
          type="button"
          className="primary-button"
          onClick={onComplete}
          disabled={isCompleting}
        >
          {isCompleting ? 'Completing…' : 'Finish interview'}
        </button>
      ) : (
        <div className="feedback-actions">
          <button
            type="button"
            className="primary-button"
            onClick={onContinue}
            disabled={isGenerating || isCompleting}
          >
            {isGenerating ? 'Preparing next question…' : 'Continue'}
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={onComplete}
            disabled={isCompleting || isGenerating}
          >
            {isCompleting ? 'Ending interview…' : 'End interview'}
          </button>
        </div>
      )}
    </section>
  )
}
