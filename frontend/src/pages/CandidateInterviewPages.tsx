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

type CodingLanguage = 'python' | 'javascript' | 'java' | 'cpp'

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
  onRetryEvaluation,
  onCheckCodeResult,
  onRunCode,
  onSubmitAnswer,
}: CandidateQuestionPageProps) {
  const isCodingQuestion = stage === 'CODING'
  const [voiceLanguage, setVoiceLanguage] = useState('en-IN')
  const voiceScope = `${stage}:${question}`
  const [listeningScope, setListeningScope] = useState('')
  const [voiceMessage, setVoiceMessage] = useState({ scope: '', text: '' })
  const recognitionRef = useRef<VoiceRecognition | null>(null)
  const voiceBaseTextRef = useRef('')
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
    const activeRecognition = recognitionRef.current
    recognitionRef.current = null
    activeRecognition?.abort()
    window.speechSynthesis?.cancel()
  }, [question, stage])

  function setVoiceStatus(text: string) {
    setVoiceMessage({ scope: voiceScope, text })
  }

  function readQuestionAloud() {
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
      setVoiceStatus('Read-aloud is not available in this app. You can read the question above.')
      return
    }

    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(question)
    utterance.lang = voiceLanguage
    utterance.onend = () => setVoiceStatus('Question read aloud.')
    utterance.onerror = () => setVoiceStatus('Could not read the question aloud. You can read it above.')
    setVoiceStatus('Reading the question aloud…')
    window.speechSynthesis.speak(utterance)
  }

  function startVoiceAnswer() {
    const Recognition = (window as VoiceRecognitionWindow).SpeechRecognition
      ?? (window as VoiceRecognitionWindow).webkitSpeechRecognition
    if (!Recognition) {
      setVoiceStatus('Live speech transcription is not available in this app. You can type your answer instead.')
      return
    }

    try {
      const recognition = new Recognition()
      recognition.lang = voiceLanguage
      recognition.continuous = true
      recognition.interimResults = true
      voiceBaseTextRef.current = answeredText.trim()
        ? `${answeredText.trim()}\n`
        : ''
      recognition.onresult = (event) => {
        const transcript = Array.from(event.results)
          .map((result) => result[0].transcript)
          .join('')
        onAnswerChange(`${voiceBaseTextRef.current}${transcript}`.slice(0, 20_000))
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
            <option value="java">Java</option>
            <option value="cpp">C++</option>
          </select>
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
              <div className="voice-orb" aria-hidden="true"><span /></div>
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
              <button type="button" className="secondary-button" onClick={readQuestionAloud} disabled={savingAnswer || answerEvaluated}>
                Read question aloud
              </button>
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
          </section>
          <label htmlFor="candidate-answer">Your answer</label>
          <textarea
            id="candidate-answer"
            value={answeredText}
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) =>
              onAnswerChange(event.currentTarget.value)
            }
            rows={6}
            maxLength={20_000}
            placeholder={isListening ? 'Your spoken answer will appear here…' : 'Type your answer here or use voice practice…'}
            disabled={savingAnswer || answerEvaluated || isListening}
          />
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
