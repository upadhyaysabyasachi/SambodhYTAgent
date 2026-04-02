"use client";

import { useEffect, useState } from "react";
import { getTodayStats, triggerPipeline, type TodayStats } from "@/lib/api";

export default function DashboardHome() {
  const [stats, setStats] = useState<TodayStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchStats = async () => {
    try {
      const data = await getTodayStats();
      setStats(data);
      setError(null);
    } catch {
      setError("Failed to load stats. Is the backend running?");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  const handleTrigger = async () => {
    setRunning(true);
    try {
      await triggerPipeline();
      await fetchStats();
    } catch {
      setError("Pipeline trigger failed");
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <div className="text-gray-500">Loading dashboard...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Today&apos;s Overview</h2>
        <button
          onClick={handleTrigger}
          disabled={running}
          className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {running ? "Running Pipeline..." : "Trigger Pipeline"}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-lg text-sm">
          {error}
        </div>
      )}

      {stats && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard
              label="Pipeline Runs"
              value={stats.pipeline_runs}
              status={stats.latest_run?.status}
            />
            <StatCard label="Articles Processed" value={stats.articles_processed} />
            <StatCard label="UPSC Relevant" value={stats.articles_relevant} />
            <StatCard label="Content Pieces" value={stats.content_pieces} />
          </div>

          {Object.keys(stats.content_by_platform).length > 0 && (
            <div className="bg-white rounded-lg border p-4">
              <h3 className="font-semibold mb-3">Content by Platform</h3>
              <div className="flex gap-6">
                {Object.entries(stats.content_by_platform).map(([platform, count]) => (
                  <div key={platform} className="text-center">
                    <div className="text-2xl font-bold text-blue-600">{count}</div>
                    <div className="text-xs text-gray-500 capitalize">{platform}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {stats.latest_run && (
            <div className="bg-white rounded-lg border p-4">
              <h3 className="font-semibold mb-3">Latest Pipeline Run</h3>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div>Status: <StatusBadge status={stats.latest_run.status} /></div>
                <div>Triggered: {stats.latest_run.triggered_by}</div>
                <div>Started: {formatTime(stats.latest_run.started_at)}</div>
                <div>Completed: {formatTime(stats.latest_run.completed_at)}</div>
              </div>
              {Object.keys(stats.latest_run.stats).length > 0 && (
                <pre className="mt-3 text-xs text-gray-500 bg-gray-50 p-2 rounded overflow-auto">
                  {JSON.stringify(stats.latest_run.stats, null, 2)}
                </pre>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function StatCard({ label, value, status }: { label: string; value: number; status?: string }) {
  return (
    <div className="bg-white rounded-lg border p-4">
      <div className="text-sm text-gray-500">{label}</div>
      <div className="text-3xl font-bold mt-1">{value}</div>
      {status && <StatusBadge status={status} />}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    completed: "bg-green-100 text-green-700",
    failed: "bg-red-100 text-red-700",
    pending: "bg-gray-100 text-gray-700",
    fetching: "bg-blue-100 text-blue-700",
    filtering: "bg-blue-100 text-blue-700",
    mapping: "bg-blue-100 text-blue-700",
    generating: "bg-purple-100 text-purple-700",
  };
  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${colors[status] || "bg-gray-100 text-gray-700"}`}>
      {status}
    </span>
  );
}

function formatTime(t: string | null) {
  if (!t) return "—";
  return new Date(t).toLocaleTimeString();
}
