import type { ReactNode } from "react"
import Markdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

// Draws the markdown that the agent writes, such as `**bold**`, `*italic*`,
// `-` lists, links, and tables, as styled elements. The agent replies in
// markdown, so a screen that printed the text as it is would show the
// asterisks and dashes themselves.
//
// `react-markdown` turns the text into React elements and never builds an
// HTML string, so a reply cannot put a `<script>` tag or an `onclick`
// attribute into the page. Raw HTML in the text is shown as text. `remark-gfm`
// adds tables, which plain markdown does not have. Every element below takes
// its size, color, spacing, and corner from the same tokens and scales as the
// rest of the app, so a reply looks like the page around it.

// A heading in a reply is drawn as a bold line, not as an `<h1>` to `<h6>`.
// A session bubble sits inside a page that already has its own headings, and a
// second heading outline inside each bubble would confuse a screen reader.
function ReplyHeading({ children }: { children?: ReactNode }) {
  return <p className="text-title-md text-on-surface">{children}</p>
}

// One entry per markdown element. Text size is not set here, so a paragraph,
// a list item, and a quote use the size of the `MarkdownText` that holds them.
// Tables are the exception: their cells use `text-body-md` so a table of
// several columns fits in a narrow session drawer.
const markdownComponents: Components = {
  p: ({ children }) => <p className="leading-relaxed whitespace-pre-line">{children}</p>,
  strong: ({ children }) => <strong className="font-semibold text-on-surface">{children}</strong>,
  em: ({ children }) => <em className="italic">{children}</em>,
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="text-primary underline underline-offset-2 hover:text-primary-fixed-dim"
    >
      {children}
    </a>
  ),
  ul: ({ children }) => <ul className="list-disc space-y-1 pl-6">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal space-y-1 pl-6">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  h1: ReplyHeading,
  h2: ReplyHeading,
  h3: ReplyHeading,
  h4: ReplyHeading,
  h5: ReplyHeading,
  h6: ReplyHeading,
  blockquote: ({ children }) => (
    <blockquote className="space-y-2 border-l-2 border-outline-variant pl-3 text-on-surface-variant">
      {children}
    </blockquote>
  ),
  hr: () => <hr className="border-surface-container-high" />,
  code: ({ children }) => (
    <code className="rounded-shape-xs bg-surface-container px-1 font-mono text-body-md">{children}</code>
  ),
  pre: ({ children }) => (
    <pre className="overflow-x-auto rounded-shape-sm bg-surface-container p-3 text-body-md">{children}</pre>
  ),
  table: ({ children }) => (
    <div className="overflow-x-auto rounded-shape-sm border border-surface-container-high">
      <table className="w-full border-collapse text-left text-body-md">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="bg-surface-container px-3 py-2 text-label-lg font-semibold text-on-surface">{children}</th>
  ),
  td: ({ children }) => (
    <td className="border-t border-surface-container-high px-3 py-2 align-top">{children}</td>
  ),
}

type MarkdownTextProps = {
  // The markdown the agent wrote.
  text: string
  // Size and color of the text, such as `text-body-lg`. Defaults to `text-body-lg`.
  textClassName?: string
}

// The agent's words as formatted text. Images are left out of the output,
// because a reply has no way to show a picture the app has not fetched, and an
// image address written by the model would make the browser load it.
export function MarkdownText({ text, textClassName = "text-body-lg" }: MarkdownTextProps) {
  return (
    <div className={`flex flex-col gap-3 ${textClassName}`}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={markdownComponents}
        disallowedElements={["img"]}
        unwrapDisallowed
      >
        {text}
      </Markdown>
    </div>
  )
}
