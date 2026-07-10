import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Renders assistant answers as clean, readable Markdown. Element styles are
// set here (rather than a typography plugin) to keep the bundle small and the
// look consistent with the civic theme.
export function Markdown({ children }: { children: string }) {
  return (
    <div className="text-sm leading-relaxed text-card-foreground">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => (
            <p className="mb-2 last:mb-0">{children}</p>
          ),
          ul: ({ children }) => (
            <ul className="my-2 list-disc space-y-1 pl-5 marker:text-primary/60 last:mb-0">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="my-2 list-decimal space-y-1 pl-5 marker:text-muted-foreground last:mb-0">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="pl-1">{children}</li>,
          strong: ({ children }) => (
            <strong className="font-semibold text-foreground">{children}</strong>
          ),
          a: ({ children, href }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-primary underline underline-offset-2"
            >
              {children}
            </a>
          ),
          h1: ({ children }) => (
            <h3 className="mt-1 mb-1.5 font-heading text-base font-semibold">
              {children}
            </h3>
          ),
          h2: ({ children }) => (
            <h3 className="mt-1 mb-1.5 font-heading text-base font-semibold">
              {children}
            </h3>
          ),
          h3: ({ children }) => (
            <h3 className="mt-1 mb-1.5 font-heading text-sm font-semibold">
              {children}
            </h3>
          ),
          code: ({ children }) => (
            <code className="rounded bg-muted px-1 py-0.5 font-mono text-xs">
              {children}
            </code>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
