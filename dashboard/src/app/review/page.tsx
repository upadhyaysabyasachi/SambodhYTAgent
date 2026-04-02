"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getContent, approveContent, rejectContent, type ContentPiece } from "@/lib/api";

export default function ReviewPage() {
  const [drafts, setDrafts] = useState<ContentPiece[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchDrafts = () => {
    setLoading(true);
    getContent({ status: "draft" })
      .then(setDrafts)
      .catch(() => setDrafts([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchDrafts();
  }, []);

  const handleApprove = async (id: string) => {
    await approveContent(id);
    setDrafts((prev) => prev.filter((p) => p.id !== id));
  };

  const handleReject = async (id: string) => {
    await rejectContent(id);
    setDrafts((prev) => prev.filter((p) => p.id !== id));
  };

  const handleBulkApprove = async () => {
    for (const piece of drafts) {
      await approveContent(piece.id);
    }
    setDrafts([]);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Review Queue</h2>
        {drafts.length > 0 && (
          <button
            onClick={handleBulkApprove}
            className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-green-700"
          >
            Approve All ({drafts.length})
          </button>
        )}
      </div>

      {loading ? (
        <div className="text-gray-500">Loading...</div>
      ) : drafts.length === 0 ? (
        <div className="bg-green-50 text-green-700 p-4 rounded-lg">
          All caught up! No drafts pending review.
        </div>
      ) : (
        <div className="space-y-2">
          {drafts.map((piece) => (
            <div key={piece.id} className="bg-white rounded-lg border p-4 flex items-center justify-between">
              <Link href={`/content/${piece.id}`} className="flex-1 hover:text-blue-700">
                <div className="font-medium">{piece.title || "Untitled"}</div>
                <div className="flex gap-2 mt-1">
                  <span className="px-2 py-0.5 rounded text-xs bg-gray-100 capitalize">{piece.platform}</span>
                  <span className="px-2 py-0.5 rounded text-xs bg-gray-100">{piece.content_format}</span>
                  {piece.gs_paper && (
                    <span className="px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700">{piece.gs_paper}</span>
                  )}
                </div>
              </Link>
              <div className="flex gap-2 ml-4">
                <button
                  onClick={() => handleApprove(piece.id)}
                  className="bg-green-100 text-green-700 px-3 py-1 rounded text-sm hover:bg-green-200"
                >
                  Approve
                </button>
                <button
                  onClick={() => handleReject(piece.id)}
                  className="bg-red-100 text-red-700 px-3 py-1 rounded text-sm hover:bg-red-200"
                >
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
