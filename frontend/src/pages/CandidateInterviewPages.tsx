import type { ChangeEvent } from 'react'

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
  const codeEntryDisabled = isRunningCode
    || codingExecutionStatus === 'RUNNING'
    || savingAnswer
    || answerEvaluated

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
          <label htmlFor="candidate-answer">Your answer</label>
          <textarea
            id="candidate-answer"
            value={answeredText}
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) =>
              onAnswerChange(event.currentTarget.value)
            }
            rows={6}
            maxLength={20_000}
            placeholder="Type your answer here..."
            disabled={savingAnswer || answerEvaluated}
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
