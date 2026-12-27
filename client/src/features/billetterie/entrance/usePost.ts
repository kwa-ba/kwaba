import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { letIn, readCode, readKeptList, readSession, searchPasses, sendRecorded, unreachable } from "./api";
import { countsWith, guestsOf, noteEntered, readAlone, type Request, searchAlone } from "./offline";
import { dropStored, loadStored, loadWaiting, saveStored, saveWaiting } from "./store";
import type { EntranceSession, HiddenGuest, OverFull, PassView, Reading } from "./types";
import { forgetPage, keepPage } from "./worker";

const WAITING_MS = 4000;
const ONLINE_MS = 20_000;
/** Without network: tried again often, so that the reception starts again by itself. */
const OFFLINE_MS = 5000;
/** A big list is loaded less often. */
const [BIG_LIST, BIG_LIST_MS] = [400, 60_000];
/** The list is what makes a cut harmless: lost on the way, it is asked again soon. */
const LIST_AGAIN_MS = 3000;
const SENT_AT_ONCE = 200;

export interface Post {
  token: string;
  /** No answer from the server, or no network at all. */
  offline: boolean;
  /** This phone goes on alone: main phone, with its list. */
  alone: boolean;
  keeps: { guests: number; at: string } | null;
  /** The phone could not write the list. */
  noRoom: boolean;
  waiting: number;
  over: OverFull[];
  forgetOver: () => void;
  send: (momentId: string, request: Request) => Promise<Reading>;
  search: (momentId: string, text: string) => Promise<(PassView | HiddenGuest)[]>;
  retry: () => void;
}

/** This phone of the reception: its session, and for the main one the list that lets it work without network. */
export function usePost(token: string): { post: Post; session: EntranceSession | null | undefined; loading: boolean } {
  const [, redraw] = useState(0);
  const [over, setOver] = useState<OverFull[]>([]);
  const [noRoom, setNoRoom] = useState(false);
  const flushing = useRef<Promise<void> | null>(null);
  /** Grows with each entry: a list asked before it is already out of date. */
  const entries = useRef(0);

  /** Sends what was recorded alone. Each entry keeps its identifier: sent twice, it counts once. */
  const flush = useCallback(() => {
    flushing.current ??= (async () => {
      for (let batch = loadWaiting(token).slice(0, SENT_AT_ONCE); batch.length; batch = loadWaiting(token).slice(0, SENT_AT_ONCE)) {
        const answer = await sendRecorded(token, batch);
        const done = new Set(answer.done);
        const stored = loadStored(token);
        if (stored) {
          const list = batch.filter((e) => done.has(e.attempt)).reduce((all, e) => {
            const pass = all.passes.find((p) => p.id === e.pass_id);
            return pass && !pass.honour ? noteEntered(all, pass.id, pass.entered + e.count) : all;
          }, stored.list);
          saveStored(token, { ...stored, list });
        }
        saveWaiting(token, loadWaiting(token).filter((e) => !done.has(e.attempt)));
        if (answer.over.length) setOver((before) => [...before, ...answer.over]);
        redraw((n) => n + 1);
        if (!done.size) return;
      }
    })().finally(() => { flushing.current = null; });
    return flushing.current;
  }, [token]);

  const { data, error, isPending, refetch, dataUpdatedAt } = useQuery({
    queryKey: ["entree", token], networkMode: "always", retry: false,
    queryFn: async () => {
      // First, so that the totals of the answer include them. Refused (access taken away): kept on the phone
      await flush().catch((error) => { if (unreachable(error)) throw error; });
      return readSession(token);
    },
    // Waiting: the answer of the manager. Then: the entries of the other phones, and an access taken away
    refetchInterval: (query) => (query.state.status === "error" ? OFFLINE_MS : query.state.data?.status === "waiting" ? WAITING_MS : ONLINE_MS),
  });

  // A refusal is not a cut: the server answered
  const cut = !!error && unreachable(error);
  const stored = typeof window === "undefined" || isPending ? null : loadStored(token);
  const waiting = stored || data ? loadWaiting(token) : [];
  // Page opened again without network: the session kept with the list
  const session = data ?? (cut ? stored?.session : data);

  useEffect(() => {
    const again = () => { refetch(); };
    window.addEventListener("online", again);
    window.addEventListener("offline", again);
    return () => { window.removeEventListener("online", again); window.removeEventListener("offline", again); };
  }, [refetch]);

  // After each answer of the server: the main phone renews its list, the others keep nothing
  useEffect(() => {
    if (data === undefined || error) return;
    let left = false;
    let again: ReturnType<typeof setTimeout> | undefined;
    const main = data?.status === "authorized" && !!data.is_main;
    if (!main) {
      dropStored(token);
      forgetPage();
      return;
    }
    const before = loadStored(token);
    const recent = before && before.list.passes.length > BIG_LIST && Date.now() - new Date(before.at).getTime() < BIG_LIST_MS;
    if (recent) {
      saveStored(token, { ...before, session: data });
      return;
    }
    const known = entries.current;
    readKeptList(token).then((list) => {
      if (left || known !== entries.current) return;
      setNoRoom(!saveStored(token, { session: data, list, at: new Date().toISOString() }));
      keepPage();
      redraw((n) => n + 1);
    }, () => { if (!left) again = setTimeout(refetch, LIST_AGAIN_MS); });
    return () => { left = true; clearTimeout(again); };
  }, [token, data, dataUpdatedAt, error, refetch]);

  const alone = cut && !!stored && !!session?.is_main;
  const send = async (momentId: string, request: Request): Promise<Reading> => {
    if (!alone) {
      try {
        // An entry still on this phone would be unknown to the server
        if (loadWaiting(token).length) await flush();
        const answer = await (request.kind === "code" ? readCode(token, momentId, request.code, request.attempt)
          : letIn(token, { moment_id: momentId, pass_id: request.pass.id, count: request.count, how: request.how, attempt: request.attempt }));
        const kept = loadStored(token);
        if (answer.result === "entered") {
          entries.current += 1;
          if (kept && answer.pass) saveStored(token, { ...kept, list: noteEntered(kept.list, answer.pass.id, answer.pass.entered) });
        }
        refetch();
        return answer;
      } catch (error) {
        if (!unreachable(error)) throw error;
        refetch();
        if (!session?.is_main || !loadStored(token)) throw error;
      }
    }
    const kept = loadStored(token);
    if (!kept) throw new Error("no list");
    const { reading, recorded } = await readAlone(kept, loadWaiting(token), momentId, request);
    if (recorded) {
      const all = loadWaiting(token);
      if (!all.some((e) => e.attempt === recorded.attempt)) saveWaiting(token, [...all, recorded]);
      entries.current += 1;
      redraw((n) => n + 1);
    }
    return reading;
  };
  const search = async (momentId: string, text: string) => {
    if (!alone) return searchPasses(token, momentId, text);
    const kept = loadStored(token);
    return kept ? searchAlone(kept, loadWaiting(token), momentId, text) : [];
  };

  return {
    session: session && { ...session, moments: session.moments?.map((m) => ({ ...m, ...countsWith(m, m.id, waiting) })) },
    loading: isPending,
    post: {
      token, offline: cut, alone, noRoom, send, search, over, waiting: waiting.length, forgetOver: () => setOver([]), retry: () => { refetch(); },
      keeps: stored && session?.is_main ? { guests: guestsOf(stored.list), at: stored.at } : null,
    },
  };
}
