"use client";

import { AppShell } from "@/components/AppShell";
import { QueueBoard } from "@/components/QueueBoard";
import { ApiError, fetchQueue } from "@/lib/api";
import { defaultQueue } from "@/lib/rules";
import { useSession } from "@/lib/session";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

export default function QueuePage() {
  return (
    <AppShell>
      <QueueScreen />
    </AppShell>
  );
}

function QueueScreen() {
  const { session } = useSession();
  const [queue, setQueue] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const activeQueue = queue || (session ? defaultQueue(session) : "general");
  const board = useQuery({
    queryKey: ["queue", activeQueue, status],
    queryFn: () => fetchQueue(activeQueue, status),
    enabled: Boolean(session),
  });

  if (!session) {
    return null;
  }

  return (
    <>
      {board.isError ? (
        <p className="alert page-pad" role="alert">
          {board.error instanceof ApiError ? board.error.message : "The queue could not be loaded."}
        </p>
      ) : null}
      {board.data ? (
        <QueueBoard
          viewer={session}
          tickets={board.data.tickets}
          queue={board.data.queue}
          status={status}
          priority={priority}
          onQueueChange={setQueue}
          onStatusChange={setStatus}
          onPriorityChange={setPriority}
        />
      ) : (
        <p className="muted page-pad">Loading the queue…</p>
      )}
    </>
  );
}
