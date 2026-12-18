import type { Experience, Language, Pathway } from "../mission/types";
import type { EngineState } from "../mission/engine";

export interface User { id: number; username: string; role: "trainee" | "admin"; displayName: string; isDevAccount: boolean }
export interface Profile { industry: string | null; designation: string | null; experience: Experience | null; pathway: Pathway; language: Language; complete: boolean }
export interface Me { user: User; profile: Profile }

export interface CatalogueDesignation { id: string; categories: string[] }
export interface CatalogueIndustry { id: string; accent: string; designations: CatalogueDesignation[]; categories: string[] }
export interface Catalogue { schemaVersion: number; levels: { level: number; id: string }[]; experienceLevels: Experience[]; pathways: Pathway[]; languages: Language[]; industries: CatalogueIndustry[] }

export type LevelStatus = "available" | "locked" | "upcoming";
export interface LevelEntry {
  level: number; status: LevelStatus; missionId: string | null; reason?: string | null; lockedByProgress?: boolean;
  titleKey?: string; subtitleKey?: string; attempts?: number; bestScore?: number | null; bestOutcome?: string | null; passed?: boolean;
}
export interface MissionGrid { industry: string; designation: string; categories: { category: string; levels: LevelEntry[] }[] }

export interface SessionResult {
  score: number; outcome: string; basePoints: number; penalties: Record<string, number>;
  requiredSteps: number; completedRequiredSteps: number; completedSteps: string[]; missedConcepts: string[];
  counters: Record<string, number>; criticalCounts: Record<string, number>;
  missionId: string; retryCount: number; finalState: string; endReason: string; totalMs: number; activeMs: number;
  startedAt: number; completedAt: number; experience: Experience; pathway: Pathway;
  debriefKeys: string[];
  mcq?: { correct: number; total: number; passed: boolean };
  learning?: Learning;
}

export interface Learning {
  missionPassed: boolean; mcqPassed: boolean; criteriaMet: boolean; conceptsToReview: string[];
  remediation: { missionId: string; nextVariant: string; suggestPip: boolean } | null; progressionEligible: boolean;
}

export interface McqQuestion { id: string; stemKey: string; options: { id: string; textKey: string }[]; reviewStatus: string }
export interface McqResultItem { id: string; chosen: string; correct: string; isCorrect: boolean; explanationKey: string; concept: string; stemKey: string; options: { id: string; textKey: string }[]; referenceIds: string[] }
export interface McqResult { correct: number; total: number; passed: boolean; questions: McqResultItem[]; learning: Learning }

export interface SessionInfo {
  id: string; missionId: string; missionVersion: number; state: string; experience: Experience; pathway: Pathway;
  retryCount: number; startedAt: number; endedAt: number | null; endReason: string | null; lastSeq: number;
  hintBudget: number; engine: EngineState; focusConcepts: string[]; result: SessionResult | null;
  variant: string; pausedMs: number; pausedAt: number | null; serverTime: number;
}

export interface EventResult { seq: number; accepted: boolean; outcome: string; detail: Record<string, unknown> }
export interface EventsResponse { results: EventResult[]; session: SessionInfo }
export interface StoredEvent { seq: number; type: string; target: string | null; value: string | null; accepted: number; outcome: string }

// ---------------------------------------------------------------- AI agents
export type Verdict = "ready" | "supervised" | "not_ready" | "insufficient_evidence";
export interface AiItem { code: string; params: Record<string, unknown> }
export interface AiNarrative { summary: string; points: string[]; provider: string; model: string; language: string }
export interface ReadinessFactor { id: string; score: number; weight: number; detail: Record<string, unknown> }
export interface ReadinessGap { concept: string; count: number; of: number; safetyCritical: boolean; current: boolean }
export interface ReadinessTrendPoint { sessionId?: string; missionId: string; variant: string; score: number; outcome: string; mcqPct: number | null; critical: number; startedAt: number }
export interface ReadinessAssessment {
  verdict: Verdict; score: number | null; confidence: "low" | "medium" | "high";
  factors: ReadinessFactor[]; gates: AiItem[]; caps: AiItem[]; actions: AiItem[]; strengths: string[]; gaps: ReadinessGap[];
  evidence: { totalAttempts: number; abandonedAttempts: number; completedAttempts: number; knowledgeChecks: number; lastActivity: number | null;
    requiredMissions: { id: string; titleKey: string; attempts: number; bestScore: number | null; learningMet: boolean }[]; trend: ReadinessTrendPoint[] };
  profile: { experience: string | null; pathway: string; designation: string | null; industry: string | null };
  thresholds: { ready: number; supervised: number }; policyVersion: number; policyReviewStatus: string;
  engine: string; fingerprint: string; generatedAt: number; requiresSignoff: boolean;
}
export interface StoredAssessment {
  id: number; userId: number; createdAt: number; verdict: Verdict; score: number | null; confidence: string; fingerprint: string;
  reviewDecision: "endorsed" | "overridden" | null; finalVerdict: Verdict | null; reviewNote: string | null; reviewedAt: number | null;
  reviewerName: string | null; narrative: AiNarrative | null; assessment?: ReadinessAssessment; upgradedByReviewer?: boolean;
}
export interface MyReadiness { assessment: ReadinessAssessment; review: StoredAssessment | null; reviewCurrent: boolean }
export interface CoachFeedback {
  sessionId: string; missionId: string; headline: string; strengths: AiItem[]; improvements: AiItem[]; nextSteps: AiItem[];
  trend: { score: number; outcome: string; variant: string }[]; narrative: AiNarrative | null;
}
export interface AiStatus { agents: string[]; engine: string; narrativeEnabled: boolean; provider: string | null; model: string | null; policyVersion: number; policyReviewStatus: string }
export interface ReadinessRow {
  userId: number; username: string; displayName: string; isDevAccount: boolean; designation: string | null; experience: string | null; pathway: string;
  verdict: Verdict; score: number | null; confidence: string; gates: string[]; caps: string[]; lastActivity: number | null;
  review: StoredAssessment | null; reviewCurrent: boolean;
  isDemo: boolean; topReason: (AiItem & { group: "gate" | "cap" }) | null;
}
export interface DemoStatus { demoTrainees: number; seedOnStartup: boolean; password: string | null }
export interface CohortInsights {
  trainees: number; assessedTrainees: number; readinessDistribution: Record<Verdict, number>;
  conceptGaps: { concept: string; trainees: number; pct: number; safetyCritical: boolean }[];
  variants: { missionId: string; titleKey?: string; variant: string; attempts: number; critical: number; criticalRate: number; avgScore: number }[];
  byExperience: { experience: string; trainees: number; avgScore: number }[];
  atRisk: { userId: number; attempts: number; score: number | null }[]; awaitingSignoff: { userId: number; verdict: Verdict }[];
  recommendations: AiItem[]; narrative: AiNarrative | null;
}
