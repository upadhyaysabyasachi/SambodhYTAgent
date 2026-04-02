"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  getContentPiece,
  approveContent,
  rejectContent,
  type ContentPiece,
  type ContentVersion,
} from "@/lib/api";

export default function ContentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const [piece, setPiece] = useState<ContentPiece | null>(null);
  const [versions, setVersions] = useState<ContentVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState(false);

  useEffect(() => {
    getContentPiece(id)
      .then((data) => {
        setPiece(data.piece);
        setVersions(data.versions);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [id]);

  const handleApprove = async () => {
    setActing(true);
    await approveContent(id);
    setPiece((p) => (p ? { ...p, status: "approved" } : p));
    setActing(false);
  };

  const handleReject = async () => {
    setActing(true);
    await rejectContent(id);
    setPiece((p) => (p ? { ...p, status: "archived" } : p));
    setActing(false);
  };

  if (loading) return <div className="text-gray-500">Loading...</div>;
  if (!piece) return <div className="text-red-500">Content not found</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <button onClick={() => router.back()} className="text-sm text-blue-600 hover:underline mb-1">
            &larr; Back
          </button>
          <h2 className="text-2xl font-bold">{piece.title || "Untitled"}</h2>
          <div className="flex gap-2 mt-1">
            <span className="px-2 py-0.5 rounded text-xs bg-gray-100 capitalize">{piece.platform}</span>
            <span className="px-2 py-0.5 rounded text-xs bg-gray-100">{piece.content_format}</span>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${
              piece.status === "approved" ? "bg-green-100 text-green-700" :
              piece.status === "draft" ? "bg-yellow-100 text-yellow-700" :
              "bg-gray-100 text-gray-700"
            }`}>
              {piece.status}
            </span>
            {piece.gs_paper && (
              <span className="px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700">{piece.gs_paper}</span>
            )}
          </div>
        </div>

        {piece.status === "draft" && (
          <div className="flex gap-2">
            <button
              onClick={handleApprove}
              disabled={acting}
              className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-green-700 disabled:opacity-50"
            >
              Approve
            </button>
            <button
              onClick={handleReject}
              disabled={acting}
              className="bg-red-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-red-700 disabled:opacity-50"
            >
              Reject
            </button>
          </div>
        )}
      </div>

      {/* Syllabus Tags */}
      {piece.syllabus_tags.length > 0 && (
        <div className="flex gap-1 flex-wrap">
          {piece.syllabus_tags.map((tag) => (
            <span key={tag} className="px-2 py-0.5 rounded-full text-xs bg-blue-50 text-blue-600">
              {tag}
            </span>
          ))}
        </div>
      )}

      {/* Content Body */}
      <div className="bg-white rounded-lg border p-6">
        <h3 className="font-semibold mb-3">Content</h3>
        <pre className="text-sm whitespace-pre-wrap bg-gray-50 p-4 rounded-lg overflow-auto max-h-[600px]">
          {JSON.stringify(piece.content_body, null, 2)}
        </pre>
      </div>

      {/* Version History */}
      {versions.length > 0 && (
        <div className="bg-white rounded-lg border p-4">
          <h3 className="font-semibold mb-3">Version History ({versions.length})</h3>
          <div className="space-y-2">
            {versions.map((v) => (
              <div key={v.id} className="text-sm border-l-2 border-gray-200 pl-3">
                <div className="flex gap-2 items-center">
                  <span className="font-medium">v{v.version_number}</span>
                  <span className="text-xs bg-gray-100 px-2 py-0.5 rounded">{v.edited_by}</span>
                  <span className="text-xs text-gray-400">{new Date(v.created_at).toLocaleString()}</span>
                </div>
                {v.editor_note && <div className="text-xs text-gray-500 mt-1">{v.editor_note}</div>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
