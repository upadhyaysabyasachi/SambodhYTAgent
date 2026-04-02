"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  getContent,
  publishContent,
  getPublishStatus,
  type ContentPiece,
  type Publication,
} from "@/lib/api";

export default function PublishPage() {
  const [approved, setApproved] = useState<ContentPiece[]>([]);
  const [published, setPublished] = useState<Publication[]>([]);
  const [loading, setLoading] = useState(true);
  const [publishing, setPublishing] = useState<Record<string, boolean>>({});
  const [videoIds, setVideoIds] = useState<Record<string, string>>({});

  useEffect(() => {
    Promise.all([
      getContent({ status: "approved" }),
      getPublishStatus(),
    ])
      .then(([a, p]) => {
        setApproved(a);
        setPublished(p);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handlePublish = async (piece: ContentPiece) => {
    setPublishing((p) => ({ ...p, [piece.id]: true }));
    try {
      const options: Record<string, string> = {};
      if (piece.platform === "youtube" && videoIds[piece.id]) {
        options.video_id = videoIds[piece.id];
      }
      const result = await publishContent(piece.id, options);
      if (result.success) {
        setApproved((prev) => prev.filter((p) => p.id !== piece.id));
        // Refresh published list
        const pubs = await getPublishStatus();
        setPublished(pubs);
      } else {
        alert(`Publish failed: ${result.errors.join(", ")}`);
      }
    } catch (e) {
      alert(`Publish error: ${e}`);
    } finally {
      setPublishing((p) => ({ ...p, [piece.id]: false }));
    }
  };

  if (loading) return <div className="text-gray-500">Loading...</div>;

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Publishing</h2>

      {/* Ready to Publish */}
      <div>
        <h3 className="text-lg font-semibold mb-2">
          Ready to Publish ({approved.length})
        </h3>
        {approved.length === 0 ? (
          <div className="text-gray-500 text-sm">No approved content waiting to publish.</div>
        ) : (
          <div className="space-y-2">
            {approved.map((piece) => (
              <div key={piece.id} className="bg-white rounded-lg border p-4 flex items-center gap-4">
                <Link href={`/content/${piece.id}`} className="flex-1">
                  <div className="font-medium">{piece.title || "Untitled"}</div>
                  <div className="flex gap-2 mt-1">
                    <span className="px-2 py-0.5 rounded text-xs bg-gray-100 capitalize">{piece.platform}</span>
                    <span className="px-2 py-0.5 rounded text-xs bg-gray-100">{piece.content_format}</span>
                    {piece.gs_paper && (
                      <span className="px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700">{piece.gs_paper}</span>
                    )}
                  </div>
                </Link>

                {/* YouTube needs video_id input */}
                {piece.platform === "youtube" && piece.content_format === "yt_seo" && (
                  <input
                    type="text"
                    placeholder="YouTube Video ID"
                    value={videoIds[piece.id] || ""}
                    onChange={(e) => setVideoIds((v) => ({ ...v, [piece.id]: e.target.value }))}
                    className="border rounded px-3 py-2 text-sm w-48"
                  />
                )}

                <button
                  onClick={() => handlePublish(piece)}
                  disabled={
                    publishing[piece.id] ||
                    (piece.platform === "youtube" && piece.content_format === "yt_seo" && !videoIds[piece.id])
                  }
                  className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap"
                >
                  {publishing[piece.id] ? "Publishing..." : "Publish"}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Published History */}
      <div>
        <h3 className="text-lg font-semibold mb-2">
          Published ({published.length})
        </h3>
        {published.length === 0 ? (
          <div className="text-gray-500 text-sm">No published content yet.</div>
        ) : (
          <div className="space-y-2">
            {published.map((pub) => (
              <div key={pub.id} className="bg-white rounded-lg border p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex gap-2 items-center">
                      <span className={`px-2 py-0.5 rounded text-xs font-medium capitalize ${
                        pub.status === "published" ? "bg-green-100 text-green-700" :
                        pub.status === "failed" ? "bg-red-100 text-red-700" :
                        "bg-gray-100 text-gray-700"
                      }`}>
                        {pub.status}
                      </span>
                      <span className="px-2 py-0.5 rounded text-xs bg-gray-100 capitalize">{pub.platform}</span>
                      {pub.published_at && (
                        <span className="text-xs text-gray-400">
                          {new Date(pub.published_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                    {pub.error_message && (
                      <div className="text-xs text-red-500 mt-1">{pub.error_message}</div>
                    )}
                  </div>
                  {pub.platform_post_url && (
                    <a
                      href={pub.platform_post_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm text-blue-600 hover:underline"
                    >
                      View Post
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
