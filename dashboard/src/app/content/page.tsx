"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getContent, type ContentPiece } from "@/lib/api";

const PLATFORMS = ["All", "twitter", "youtube", "instagram"];
const STATUSES = ["All", "draft", "approved", "published"];

export default function ContentPage() {
  const [pieces, setPieces] = useState<ContentPiece[]>([]);
  const [platform, setPlatform] = useState("All");
  const [status, setStatus] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const params: Record<string, string> = {};
    if (platform !== "All") params.platform = platform;
    if (status !== "All") params.status = status;
    setLoading(true);
    getContent(params)
      .then(setPieces)
      .catch(() => setPieces([]))
      .finally(() => setLoading(false));
  }, [platform, status]);

  const formatBadge = (format: string) => {
    const colors: Record<string, string> = {
      tweet: "bg-sky-100 text-sky-700",
      thread: "bg-sky-50 text-sky-600",
      yt_script: "bg-red-100 text-red-700",
      yt_shorts_script: "bg-red-50 text-red-600",
      yt_seo: "bg-orange-100 text-orange-700",
      yt_slides: "bg-orange-50 text-orange-600",
      ig_carousel: "bg-pink-100 text-pink-700",
      ig_reel_script: "bg-pink-50 text-pink-600",
      ig_story: "bg-purple-100 text-purple-700",
    };
    return colors[format] || "bg-gray-100 text-gray-600";
  };

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Generated Content</h2>

      <div className="flex gap-6">
        <div className="flex gap-2">
          <span className="text-sm text-gray-500 py-1">Platform:</span>
          {PLATFORMS.map((p) => (
            <button
              key={p}
              onClick={() => setPlatform(p)}
              className={`px-3 py-1 rounded-full text-sm capitalize ${
                platform === p ? "bg-blue-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <span className="text-sm text-gray-500 py-1">Status:</span>
          {STATUSES.map((s) => (
            <button
              key={s}
              onClick={() => setStatus(s)}
              className={`px-3 py-1 rounded-full text-sm capitalize ${
                status === s ? "bg-blue-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-gray-500">Loading content...</div>
      ) : pieces.length === 0 ? (
        <div className="text-gray-500">No content found.</div>
      ) : (
        <div className="space-y-2">
          {pieces.map((piece) => (
            <Link
              key={piece.id}
              href={`/content/${piece.id}`}
              className="block bg-white rounded-lg border p-4 hover:border-blue-300 transition-colors"
            >
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <div className="font-medium">{piece.title || "Untitled"}</div>
                  <div className="flex gap-2 mt-1">
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${formatBadge(piece.content_format)}`}>
                      {piece.content_format}
                    </span>
                    <span className="px-2 py-0.5 rounded text-xs bg-gray-100 text-gray-600 capitalize">
                      {piece.status}
                    </span>
                    {piece.gs_paper && (
                      <span className="px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700">
                        {piece.gs_paper}
                      </span>
                    )}
                  </div>
                </div>
                <div className="text-xs text-gray-400">
                  {new Date(piece.created_at).toLocaleString()}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
