"use client";
import { LanguagePicker, useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FaceLandmarker } from "@mediapipe/tasks-vision";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const MEDIAPIPE_VERSION = "1.5.0";

type Question = {
  id: number;
  section: string;
  translations?:Record<string,{prompt:string;options:string[];explanation?:string}>;
  prompt: string;
  options: string[];
  marks: number;
  selected_index: number | null;
  marked_for_review: boolean;
};
type Answer = Pick<Question, "id" | "selected_index" | "marked_for_review">;
type Solution = Pick<Question, "translations" | "prompt" | "options" | "selected_index"> & { correct_index:number; source:string; explanation:string };
type Result = { solutions?: Solution[]; score: number; wrong_count: number; status: string; section_breakdown: { section: string; score: number; correct: number; wrong: number; unanswered: number }[] };
type Attempt = {
  id: number;
  exam_id: number;
  title: string;
  subject: string;
  status: string;
  strike_count: number;
  server_expires_at?: string;
  server_now?: string;
  proctoring_enabled?: boolean;
  questions?: Question[];
  result?: Result;
};

async function postJson(path: string, body: unknown) {
  const response = await fetch(`${API_URL}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail ?? "Request failed");
  return data;
}

export default function ExamRunnerPage() {
  const tr = useText();
  const lang = useLanguage();
  const { attemptId } = useParams<{ attemptId: string }>();
  const router = useRouter();
  const [preflight, setPreflight] = useState(true);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [section, setSection] = useState("");
  const [questionIndex, setQuestionIndex] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [strikeCount, setStrikeCount] = useState(0);
  const [cameraStatus, setCameraStatus] = useState("Camera check is optional");
  const [cameraStarting, setCameraStarting] = useState(false);
  const [error, setError] = useState("");
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const detectorRef = useRef<FaceLandmarker | null>(null);
  const animationRef = useRef<number | null>(null);
  const lastFaceEventRef = useRef<string | null>(null);
  const deadlineRef = useRef(0);
  const answersRef = useRef<Answer[]>([]);
  answersRef.current = answers;

  const query = useQuery({
    queryKey: ["attempt", attemptId],
    queryFn: async () => {
      const response = await fetch(`${API_URL}/api/v1/exams/attempts/${attemptId}`, { credentials: "include" });
      if (response.status === 401) throw new Error("Please log in to access this attempt");
      if (!response.ok) throw new Error((await response.json()).detail ?? "Unable to load exam");
      return response.json() as Promise<Attempt>;
    },
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    gcTime: 0,
  });
  const attempt = query.data;
  const allQuestions = attempt?.questions ?? [];
  const sections = [...new Set(allQuestions.map((question) => question.section))];
  const activeSection = sections.includes(section) ? section : sections[0] ?? "";
  const sectionQuestions = allQuestions.filter((question) => question.section === activeSection);
  const currentQuestion = sectionQuestions[questionIndex];
  const edition = currentQuestion?.translations?.[lang] ?? currentQuestion;

  useEffect(() => {
    if (!attempt) return;
    if (attempt.status !== "IN_PROGRESS") {
      setPreflight(false);
      return;
    }
    setStrikeCount(attempt.strike_count);
    if (attempt.questions) {
      setAnswers(attempt.questions.map(({ id, selected_index, marked_for_review }) => ({
        id,
        selected_index,
        marked_for_review,
      })));
    }
    if (attempt.server_expires_at && attempt.server_now) {
      const remaining = Math.max(0, Date.parse(attempt.server_expires_at) - Date.parse(attempt.server_now));
      deadlineRef.current = performance.now() + remaining;
      setSecondsLeft(Math.ceil(remaining / 1000));
    }
  }, [attempt]);

  const stopCamera = useCallback(() => {
    if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
    detectorRef.current?.close();
    detectorRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }, []);
  useEffect(() => stopCamera, [stopCamera]);

  const submitMutation = useMutation({
    mutationFn: () => postJson(`/api/v1/exams/attempts/${attemptId}/submit`, {
      answers: answersRef.current.map(({ id, selected_index, marked_for_review }) => ({
        question_id: id,
        selected_index,
        marked_for_review,
      })),
    }) as Promise<Result>,
    onSuccess: () => {
      stopCamera();
      router.replace("/dashboard");
    },
    onError: (reason) => setError(reason.message),
  });
  const sendProctorEvent = useMutation({
    mutationFn: (event_type: "TAB_SWITCH" | "FULLSCREEN_EXIT" | "NO_FACE" | "MULTI_FACE") =>
      postJson(`/api/v1/exams/attempts/${attemptId}/proctor-event`, { event_type }),
    onSuccess: (result: { strike_count: number; auto_submitted: boolean }) => {
      setStrikeCount(result.strike_count);
      if (result.auto_submitted) {
        stopCamera();
        router.replace("/dashboard");
      }
    },
    onError: (reason) => setError(reason.message),
  });
  const reportProctorEvent = sendProctorEvent.mutate;

  const save = useCallback(async () => {
    const response = await fetch(`${API_URL}/api/v1/exams/attempts/${attemptId}/autosave`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        answers: answersRef.current.map(({ id, selected_index, marked_for_review }) => ({
          question_id: id,
          selected_index,
          marked_for_review,
        })),
      }),
    });
    if (!response.ok) throw new Error((await response.json()).detail ?? "Autosave failed");
  }, [attemptId]);

  useEffect(() => {
    if (preflight || attempt?.status !== "IN_PROGRESS") return;
    const timer = window.setInterval(() => {
      setSecondsLeft(Math.max(0, Math.ceil((deadlineRef.current - performance.now()) / 1000)));
    }, 1000);
    const autosave = window.setInterval(() => {
      save().then(() => setError("")).catch((reason: Error) => setError(reason.message));
    }, 15000);
    const onVisibilityChange = () => {
      if (attempt.proctoring_enabled && document.visibilityState === "hidden") reportProctorEvent("TAB_SWITCH");
    };
    const onFullscreenChange = () => {
      if (attempt.proctoring_enabled && !document.fullscreenElement) reportProctorEvent("FULLSCREEN_EXIT");
    };
    if (attempt.proctoring_enabled) {
      document.addEventListener("visibilitychange", onVisibilityChange);
      document.addEventListener("fullscreenchange", onFullscreenChange);
    }
    return () => {
      window.clearInterval(timer);
      window.clearInterval(autosave);
      if (attempt.proctoring_enabled) {
        document.removeEventListener("visibilitychange", onVisibilityChange);
        document.removeEventListener("fullscreenchange", onFullscreenChange);
      }
    };
  }, [preflight, attempt?.status, attempt?.proctoring_enabled, save, reportProctorEvent]);

  useEffect(() => {
    if (preflight || !attempt?.proctoring_enabled || !detectorRef.current) return;
    let active = true;
    const detector = detectorRef.current;
    const detect = () => {
      if (!active) return;
      const video = videoRef.current;
      if (video && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
        const count = detector.detectForVideo(video, performance.now()).faceLandmarks.length;
        const event = count === 0 ? "NO_FACE" : count > 1 ? "MULTI_FACE" : null;
        if (event !== lastFaceEventRef.current && event) reportProctorEvent(event);
        lastFaceEventRef.current = event;
      }
      animationRef.current = requestAnimationFrame(detect);
    };
    animationRef.current = requestAnimationFrame(detect);
    return () => {
      active = false;
      if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
    };
  }, [attempt?.proctoring_enabled, preflight, reportProctorEvent]);

  useEffect(() => {
    if (secondsLeft === 0 && !preflight && attempt?.status === "IN_PROGRESS" && submitMutation.isIdle) {
      submitMutation.mutate();
    }
  }, [secondsLeft, preflight, attempt?.status, submitMutation]);

  async function enableCamera() {
    setError("");
    setCameraStarting(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      streamRef.current = stream;
      if (!videoRef.current) return stopCamera();
      videoRef.current.srcObject = stream;
      await videoRef.current.play();
      const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
      const vision = await FilesetResolver.forVisionTasks(
        `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/wasm`,
      );
      const detector = await FaceLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        },
        runningMode: "VIDEO",
        numFaces: 2,
      });
      if (!videoRef.current) return detector.close();
      detectorRef.current = detector;
      setCameraStatus("Camera and face check ready");
    } catch (reason) {
      stopCamera();
      setCameraStatus("Camera check unavailable");
      setError(reason instanceof Error ? reason.message : "Unable to start camera check");
    } finally {
      setCameraStarting(false);
    }
  }

  async function enterFullscreen() {
    try {
      await document.documentElement.requestFullscreen();
      setError("");
    } catch {
      setError("Allow fullscreen in your browser to begin the exam.");
    }
  }

  async function beginExam() {
    if (attempt?.proctoring_enabled && !document.fullscreenElement) {
      setError("Enter fullscreen before beginning the proctored exam.");
      return;
    }
    setPreflight(false);
  }

  function updateAnswer(update: Partial<Answer>) {
    if (performance.now() >= deadlineRef.current || submitMutation.isPending) return;
    setAnswers((current) => current.map((answer) => answer.id === currentQuestion?.id ? { ...answer, ...update } : answer));
  }
  useEffect(() => {
    if (preflight || !answers.length || attempt?.status !== "IN_PROGRESS") return;
    const pending = window.setTimeout(() => {
      save().catch((reason: Error) => setError(reason.message));
    }, 300);
    return () => window.clearTimeout(pending);
  }, [answers, preflight, attempt?.status, save]);
  function goToQuestion(index: number) {
    setQuestionIndex(index);
  }
  function questionStatus(question: Question) {
    const answer = answers.find((item) => item.id === question.id);
    if (answer?.marked_for_review) return "review";
    if (answer?.selected_index !== null && answer?.selected_index !== undefined) return "answered";
    return "unanswered";
  }
  const clock = `${Math.floor(secondsLeft / 60).toString().padStart(2, "0")}:${(secondsLeft % 60).toString().padStart(2, "0")}`;

  if (query.isLoading) return <main className="grid min-h-screen place-items-center text-slate-500">{tr("Loading exam…")}</main>;
  if (query.isError) return <main className="grid min-h-screen place-items-center px-6 text-center"><div><p role="alert" className="text-red-600">{tr(query.error.message)}</p><Link className="mt-4 inline-block font-bold underline" href="/dashboard">{tr("Back to dashboard")}</Link></div></main>;
  if (!attempt) return null;
  if (attempt.status !== "IN_PROGRESS") return <ResultScreen attempt={attempt} />;

  if (preflight) return <main className="grid min-h-screen place-items-center bg-[#F7F9FC] px-5 py-10">
    <section className="w-full max-w-xl rounded-3xl bg-white p-8 shadow-xl">
      <div className="flex justify-between"><Link href="/dashboard" className="text-sm font-bold text-slate-500">{tr("← Dashboard")}</Link><LanguagePicker /></div>
      <p className="mt-8 text-xs font-bold uppercase tracking-widest text-[#C17C0A]">{tr("Before you begin")}</p>
      <h1 className="mt-2 text-3xl font-black text-[#0F1E3D]">{attempt.title}</h1>
      <p className="mt-2 text-slate-500">{tr("Your server-timed attempt has started. Complete these checks and begin promptly.")}</p>
      <div className="mt-6 grid gap-3">
        {attempt.proctoring_enabled && <button onClick={enterFullscreen} className="rounded-xl border border-slate-200 p-4 text-left font-bold hover:border-[#F5A623]">{tr("⛶ &nbsp;Enter fullscreen")}</button>}
        {attempt.proctoring_enabled && <div className="rounded-xl border border-slate-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="font-bold">{tr("Optional webcam & face check")}</p><p className="mt-1 text-sm text-slate-500">{tr(cameraStatus)}{tr(". Video is processed in your browser.")}</p></div><button disabled={cameraStarting || !!streamRef.current} onClick={enableCamera} className="shrink-0 rounded-lg bg-slate-100 px-3 py-2 text-sm font-bold">{tr(cameraStarting ? "Checking…" : "Enable camera")}</button></div>
          <video ref={videoRef} muted playsInline className={`mt-4 max-h-48 w-full rounded-lg bg-slate-900 object-cover ${streamRef.current ? "" : "hidden"}`} />
        </div>}
      </div>
      {error && <p role="alert" className="mt-4 text-sm text-red-600">{tr(error)}</p>}
      {attempt.proctoring_enabled && <p className="sub mt-4 text-sm">{tr("Switching tabs or leaving fullscreen counts as a strike. If the camera is enabled, missing or multiple faces can also trigger a strike. Three strikes submit the exam.")}</p>}
      <button disabled={cameraStarting} onClick={beginExam} className="btn mt-6 w-full">{tr("Begin exam")}</button>
    </section>
  </main>;

  return <main className="min-h-screen bg-[#F4F6FA] text-[#0F1E3D]">
    <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-5 py-4">
      <div><p className="text-xs font-bold uppercase tracking-wider text-[#C17C0A]">{attempt.subject}</p><h1 className="font-extrabold">{attempt.title}</h1></div>
      <div className="flex items-center gap-4"><LanguagePicker /><span className="hidden text-xs text-slate-500 sm:block">{tr("Autosaves every 15 seconds")}</span><span aria-live="polite" className={`rounded-lg px-4 py-2 font-mono text-lg font-black ${secondsLeft < 300 ? "bg-red-50 text-red-700" : "bg-slate-100"}`}>{clock}</span></div>
    </header>
    <div className="mx-auto grid max-w-7xl gap-5 px-4 py-6 lg:grid-cols-[1fr_290px]">
      <section>
        <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label={tr("Exam sections")}>
          {sections.map((name) => <button key={name} onClick={() => { setSection(name); setQuestionIndex(0); }} role="tab" aria-selected={activeSection === name} className={`rounded-full px-4 py-2 text-sm font-bold ${activeSection === name ? "bg-[#0F1E3D] text-white" : "bg-white text-slate-600"}`}>{name}</button>)}
        </div>
        {currentQuestion && <article className="min-h-[420px] rounded-2xl bg-white p-6 shadow-sm sm:p-9">
          <div className="flex items-center justify-between text-sm text-slate-500"><span>{tr("Question")} {questionIndex + 1} {tr("of")} {sectionQuestions.length}</span><span>{currentQuestion.marks} {tr(currentQuestion.marks === 1 ? "mark" : "marks")}</span></div>
          <h2 className="mt-7 text-xl font-bold leading-relaxed sm:text-2xl">{edition.prompt}</h2>
          <div className="mt-6 grid gap-3">{edition.options.map((option, index) => {
            const selected = answers.find((answer) => answer.id === currentQuestion.id)?.selected_index === index;
            return <button key={option} onClick={() => updateAnswer({ selected_index: index })} className={`flex items-center gap-3 rounded-xl border p-4 text-left ${selected ? "border-[#F5A623] bg-amber-50" : "border-slate-200 hover:border-slate-400"}`}><span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-sm font-bold ${selected ? "bg-[#F5A623]" : "bg-slate-100"}`}>{String.fromCharCode(65 + index)}</span>{option}</button>;
          })}</div>
          <div className="mt-8 flex flex-wrap justify-between gap-3">
            <button disabled={questionIndex === 0} onClick={() => goToQuestion(questionIndex - 1)} className="rounded-lg border border-slate-200 px-4 py-2.5 font-bold disabled:opacity-40">{tr("Previous")}</button>
            <button onClick={() => updateAnswer({ marked_for_review: !answers.find((answer) => answer.id === currentQuestion.id)?.marked_for_review })} className="rounded-lg border border-amber-300 px-4 py-2.5 font-bold text-amber-800">{tr(answers.find((answer) => answer.id === currentQuestion.id)?.marked_for_review ? "Remove review mark" : "Mark for review")}</button>
            <button disabled={questionIndex === sectionQuestions.length - 1} onClick={() => goToQuestion(questionIndex + 1)} className="rounded-lg bg-[#0F1E3D] px-4 py-2.5 font-bold text-white disabled:opacity-40">{tr("Next question")}</button>
          </div>
        </article>}
      </section>
      <aside className="h-fit rounded-2xl bg-white p-5 shadow-sm">
        {streamRef.current && <video muted playsInline autoPlay className="mb-4 max-h-40 w-full rounded-xl object-cover" ref={node => {
          videoRef.current = node;
          if (node && node.srcObject !== streamRef.current) node.srcObject = streamRef.current;
        }} />}
        <div className="flex items-center justify-between"><h2 className="font-extrabold">{tr("Question palette")}</h2><span className="text-xs text-slate-500">{allQuestions.length} {tr("total")}</span></div>
        <div className="mt-4 flex flex-wrap gap-2">{sectionQuestions.map((question, index) => {
          const state = questionStatus(question);
          return <button key={question.id} onClick={() => goToQuestion(index)} aria-label={`${tr("Question")} ${index + 1}, ${tr(state)}`} className={`grid h-10 w-10 place-items-center rounded-lg border text-sm font-bold ${state === "answered" ? "border-emerald-600 bg-emerald-600 text-white" : state === "review" ? "border-amber-500 bg-amber-100 text-amber-900" : "border-slate-200 bg-white"} ${index === questionIndex ? "ring-2 ring-[#0F1E3D] ring-offset-2" : ""}`}>{index + 1}</button>;
        })}</div>
        <div className="mt-4 grid gap-2 text-xs text-slate-600"><span>{tr("🟩 Answered")}</span><span>{tr("🟨 Marked for review")}</span><span>{tr("⬜ Unanswered")}</span></div>
        {attempt.proctoring_enabled && <p className="mt-5 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">{tr("Proctoring strikes:")} <b>{strikeCount}/3</b></p>}
        {error && <p role="alert" className="mt-3 text-sm text-red-600">{tr(error)}</p>}
        <button disabled={submitMutation.isPending} onClick={() => submitMutation.mutate()} className="mt-5 w-full rounded-lg bg-[#F5A623] px-4 py-3 font-extrabold disabled:opacity-60">{tr(submitMutation.isPending ? "Submitting…" : "Submit exam")}</button>
      </aside>
    </div>
  </main>;
}

function ResultScreen({ attempt }: { attempt: Attempt }) {
  const tr = useText();
  const lang = useLanguage();
  return <main className="grid min-h-screen place-items-center bg-[#F7F9FC] px-5 py-10"><section className="w-full max-w-xl rounded-3xl bg-white p-8 shadow-xl">
    <LanguagePicker /><p className="text-xs font-bold uppercase tracking-widest text-emerald-700">{tr("Exam submitted")}</p><h1 className="mt-2 text-3xl font-black">{attempt.title}</h1>
    {attempt.result && <><p className="mt-5 text-4xl font-black text-[#0F1E3D]">{attempt.result.score} <span className="text-lg font-semibold text-slate-500">{tr("marks")}</span></p><p className="mt-2 text-slate-600">{attempt.result.wrong_count} {tr("incorrect answers ·")} {tr(attempt.result.status.replace("_", " ").toLowerCase())}</p><div className="mt-6 grid gap-2">{attempt.result.section_breakdown.map((row) => <p key={row.section} className="rounded-lg bg-slate-50 p-3 text-sm"><b>{row.section}</b> · {row.score} {tr("marks ·")} {row.correct} {tr("correct ·")} {row.wrong} {tr("wrong ·")} {row.unanswered} {tr("skipped")}</p>)}</div></>}
    {!!attempt.result?.solutions?.length && <section className="mt-7 space-y-5">
      <h2 className="text-xl font-bold">{tr("Answers and explanations")}</h2>
      {attempt.result.solutions.map(q=>({...q,...q.translations?.[lang]})).map((q,i)=><article key={i} className="space-y-2 break-words border-t pt-4 text-sm">
        <h3 className="whitespace-pre-line font-bold">{i+1}. {q.prompt}</h3>
        <p className={q.selected_index===q.correct_index?"text-emerald-800":"text-amber-800"}>
          {q.selected_index===null?tr("Skipped"):tr("Your answer · ")+q.options[q.selected_index]}</p>
        <p className="font-bold text-emerald-800">{tr("Correct answer ·")} {q.options[q.correct_index]}</p>
        {q.explanation && <p className="whitespace-pre-line leading-6">{q.explanation}</p>}
        {q.source && <p className="sub">{tr("Source ·")} {q.source}</p>}
      </article>)}
    </section>}
    <Link href="/dashboard" className="mt-7 inline-block rounded-lg bg-[#F5A623] px-5 py-3 font-extrabold">{tr("Back to dashboard")}</Link>
  </section></main>;
}
