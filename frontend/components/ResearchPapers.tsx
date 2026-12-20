export interface Paper {
  id: string;
  title: string;
  authors: string[];
  published: string;
  abstract: string;
  url: string;
  pdf: string;
}

export default function ResearchPapers({ papers }: { papers?: Paper[] }) {
  if (!papers?.length) return null;
  return (
    <ol className="mt-3 space-y-3 text-left text-slate-900">
      {papers.map(paper => (
        <li key={paper.id} className="rounded-xl border border-slate-200 bg-white p-3">
          <p className="text-[11px] font-semibold text-slate-500">arXiv {paper.id} · {paper.published}</p>
          <a className="mt-1 block font-bold text-blue-800 hover:underline" href={paper.url} target="_blank" rel="noopener noreferrer">
            {paper.title}
          </a>
          <p className="my-1 text-xs text-slate-600">
            {paper.authors.slice(0, 4).join(", ")}{paper.authors.length > 4 && " et al."}
          </p>
          <details className="my-2 text-xs">
            <summary className="cursor-pointer font-semibold">Abstract</summary>
            <p className="mt-2 whitespace-pre-wrap break-words leading-relaxed">{paper.abstract}</p>
          </details>
          <a href={paper.pdf} className="text-xs font-bold text-blue-800 hover:underline" target="_blank" rel="noopener noreferrer">Open PDF ↗</a>
        </li>
      ))}
    </ol>
  );
}
