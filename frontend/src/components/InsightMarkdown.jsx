import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const markdownPlugins = [remarkGfm]

function elementProps({ node, ...props }) {
  void node
  return props
}

const markdownComponents = {
  h1: (props) => <h3 className="mt-6 text-xl font-extrabold text-emerald-950 first:mt-0" {...elementProps(props)} />,
  h2: (props) => <h3 className="mt-6 text-lg font-extrabold text-emerald-950 first:mt-0" {...elementProps(props)} />,
  h3: (props) => <h4 className="mt-5 text-base font-extrabold text-emerald-950 first:mt-0" {...elementProps(props)} />,
  p: (props) => <p className="mt-3 text-sm leading-7 text-slate-700 first:mt-0" {...elementProps(props)} />,
  ul: (props) => <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-slate-700" {...elementProps(props)} />,
  ol: (props) => <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-6 text-slate-700" {...elementProps(props)} />,
  li: (props) => <li className="pl-1" {...elementProps(props)} />,
  blockquote: (props) => <blockquote className="mt-4 border-l-2 border-emerald-400 pl-4 italic text-slate-700" {...elementProps(props)} />,
  a: (props) => <a className="font-semibold text-emerald-700 underline underline-offset-2 hover:text-emerald-900" {...elementProps(props)} />,
  code: (props) => <code className="rounded bg-emerald-100/70 px-1 py-0.5 font-mono text-xs text-emerald-950" {...elementProps(props)} />,
  pre: (props) => <pre className="mt-4 overflow-x-auto rounded-xl bg-emerald-950 p-4 text-emerald-50 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-emerald-50" {...elementProps(props)} />,
  table: (props) => <div className="mt-4 overflow-x-auto"><table className="w-full border-collapse text-left text-xs text-slate-700" {...elementProps(props)} /></div>,
  th: (props) => <th className="border-b border-emerald-900/15 bg-emerald-50 px-3 py-2 font-bold text-emerald-950" {...elementProps(props)} />,
  td: (props) => <td className="border-b border-emerald-900/10 px-3 py-2 align-top" {...elementProps(props)} />,
  hr: (props) => <hr className="my-6 border-emerald-900/10" {...elementProps(props)} />,
}

export default function InsightMarkdown({ content }) {
  return <div className="max-w-none break-words"><ReactMarkdown remarkPlugins={markdownPlugins} components={markdownComponents} skipHtml>{content}</ReactMarkdown></div>
}
