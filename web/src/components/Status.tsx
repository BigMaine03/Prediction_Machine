export function Loading({ message = 'Loading…' }: { message?: string }) {
  return (
    <div className="status" role="status">
      <span className="spinner" aria-hidden />
      {message}
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="status status-error" role="alert">
      <strong>Something went wrong.</strong> {message}
      {onRetry && (
        <button className="btn btn-ghost" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}
