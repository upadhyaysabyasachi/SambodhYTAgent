"use client";

import { useEffect, useState } from "react";
import { getArticles, type Article } from "@/lib/api";

const SOURCES = ["All", "The Hindu", "Indian Express", "PIB"];

export default function ArticlesPage() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [source, setSource] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const params: Record<string, string> = {};
    if (source !== "All") params.source = source;
    setLoading(true);
    getArticles(params)
      .then(setArticles)
      .catch(() => setArticles([]))
      .finally(() => setLoading(false));
  }, [source]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Articles</h2>
        <div className="flex gap-2">
          {SOURCES.map((s) => (
            <button
              key={s}
              onClick={() => setSource(s)}
              className={`px-3 py-1 rounded-full text-sm ${
                source === s
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-gray-500">Loading articles...</div>
      ) : articles.length === 0 ? (
        <div className="text-gray-500">No articles found. Run the pipeline first.</div>
      ) : (
        <div className="space-y-2">
          {articles.map((article) => (
            <div key={article.id} className="bg-white rounded-lg border p-4">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <a
                    href={article.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-blue-700 hover:underline"
                  >
                    {article.title}
                  </a>
                  <div className="flex gap-3 mt-1 text-xs text-gray-500">
                    <span>{article.source}</span>
                    {article.section && <span>{article.section}</span>}
                    <span>{new Date(article.scraped_at).toLocaleDateString()}</span>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
