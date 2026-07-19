import type { components } from './schema';

/** Acceso corto a los schemas generados del OpenAPI del backend. */
export type Schemas = components['schemas'];

export type Me = Schemas['MeRead'];
export type VacancyRead = Schemas['VacancyRead'];
export type VacancyCreate = Schemas['VacancyCreate'];
export type VacancyUpdate = Schemas['VacancyUpdate'];
export type VacancyStatus = Schemas['VacancyStatus'];
export type ContractType = Schemas['ContractType'];
export type WorkMode = Schemas['WorkMode'];
export type Seniority = Schemas['Seniority'];
export type RecruitmentSource = Schemas['RecruitmentSource'];
export type CandidateRead = Schemas['CandidateRead'];
export type CandidateCreate = Schemas['CandidateCreate'];
export type CandidateUpdate = Schemas['CandidateUpdate'];
export type CandidateState = Schemas['CandidateState'];
export type OverviewRead = Schemas['OverviewRead'];
export type FunnelRead = Schemas['FunnelRead'];
export type StageTimeRead = Schemas['StageTimeRead'];
export type UserRead = Schemas['UserRead'];
export type UserCreate = Schemas['UserCreate'];
export type UserUpdate = Schemas['UserUpdate'];
export type UserStatus = Schemas['UserStatus'];
export type PasswordReset = Schemas['PasswordReset'];
export type Role = Schemas['Role'];
/** No generado del OpenAPI estático (`gen:api` lee un doc manual): endpoint
 * nuevo `/api/v1/users/interviewers`, tipado a mano hasta la próxima regen. */
export interface InterviewerOption {
  id: string;
  full_name: string;
  role: Role;
}

export type PlanRead = Schemas['PlanRead'];
export type PlanCreate = Schemas['PlanCreate'];
export type PlanUpdate = Schemas['PlanUpdate'];

export type TenantRead = Schemas['TenantRead'];
export type TenantCreate = Schemas['TenantCreate'];
export type TenantUpdate = Schemas['TenantUpdate'];
export type TenantStatus = Schemas['TenantStatus'];
export type TenantAdminCreate = Schemas['TenantAdminCreate'];
/** No generado aún del OpenAPI estático (`gen:api` lee un doc manual): endpoints
 * nuevos `/api/v1/tenant/appearance`, tipado a mano hasta la próxima regen. */
export type TenantThemeStyle =
  | 'minimalism'
  | 'neumorphism'
  | 'skeuomorphism'
  | 'aurora'
  | 'illustrative'
  | 'glassmorphism'
  | 'claymorphism'
  | 'liquid_glass';

export type TenantTextSize = 'small' | 'medium' | 'large';

export interface TenantAppearanceRead {
  theme_style: TenantThemeStyle;
  text_size: TenantTextSize;
  primary_color: string | null;
  secondary_color: string | null;
  title_color: string | null;
  subtitle_color: string | null;
  button_text_color: string | null;
  input_text_color: string | null;
  nav_bg_color: string | null;
  nav_text_color: string | null;
  logo_url: string | null;
}

export interface TenantAppearanceUpdate {
  theme_style?: TenantThemeStyle;
  text_size?: TenantTextSize;
  primary_color?: string | null;
  secondary_color?: string | null;
  title_color?: string | null;
  subtitle_color?: string | null;
  button_text_color?: string | null;
  input_text_color?: string | null;
  nav_bg_color?: string | null;
  nav_text_color?: string | null;
}

export type StateHistoryRead = Schemas['StateHistoryRead'];
export type StateTrigger = Schemas['StateTrigger'];
export type TransitionRequest = Schemas['TransitionRequest'];
export type NoteRead = Schemas['NoteRead'];
export type NoteCreate = Schemas['NoteCreate'];

export type ResultRead = Schemas['ResultRead'];
export type ResultStatus = Schemas['ResultStatus'];
export type AssignRequest = Schemas['AssignRequest'];
export type AssignmentRead = Schemas['AssignmentRead'];
export type TestRead = Schemas['TestRead'];

export type ExamRead = Schemas['ExamRead'];
export type ExamCreate = Schemas['ExamCreate'];
export type ExamDetailRead = Schemas['ExamDetailRead'];
export type ExamStatus = Schemas['ExamStatus'];
export type ExamSource = Schemas['ExamSource'];
export type ExamResultRead = Schemas['ExamResultRead'];
export type ExamResultStatus = Schemas['ExamResultStatus'];
export type AssignExamRequest = Schemas['AssignExamRequest'];
export type ExamAssignmentRead = Schemas['ExamAssignmentRead'];
export type ExamQuestion = Schemas['ExamQuestion'];
export type ExamOption = Schemas['ExamOption'];
export type ManualExamCreate = Schemas['ManualExamCreate'];
export type PendingReviewResultRead = Schemas['PendingReviewResultRead'];
export type ManualGradeItem = Schemas['ManualGradeItem'];
export type ManualGradeRequest = Schemas['ManualGradeRequest'];

export type TestCreate = Schemas['TestCreate'];
export type TestUpdate = Schemas['TestUpdate'];
export type TestDetailRead = Schemas['TestDetailRead'];

export type DocumentRead = Schemas['DocumentRead'];
export type DocumentType = Schemas['DocumentType'];
export type DownloadUrlRead = Schemas['DownloadUrlRead'];

export type AnalysisQueuedResponse = Schemas['AnalysisQueuedResponse'];

export type InterviewRead = Schemas['InterviewRead'];
export type InterviewCreate = Schemas['InterviewCreate'];
export type InterviewKind = Schemas['InterviewKind'];
export type InterviewStatus = Schemas['InterviewStatus'];
export type MeetingProvider = Schemas['MeetingProvider'];

export type MessageRead = Schemas['MessageRead'];
export type MessageChannel = Schemas['MessageChannel'];
export type MessageStatus = Schemas['MessageStatus'];
export type MessageTrigger = Schemas['MessageTrigger'];
export type SendMessageRequest = Schemas['SendMessageRequest'];

export type SessionRead = Schemas['SessionRead'];
export type SessionDetailRead = Schemas['SessionDetailRead'];
export type ProctoringSessionStatus = Schemas['ProctoringSessionStatus'];
export type ProctoringEventType = Schemas['ProctoringEventType'];
export type ProctoringSeverity = Schemas['ProctoringSeverity'];
export type EventRead = Schemas['EventRead'];
export type EvidenceUrlRead = Schemas['EvidenceUrlRead'];
export type VideoUrlsRead = Schemas['VideoUrlsRead'];
export type VideoEntryRead = Schemas['VideoEntryRead'];
export type ProctoringVideoStatus = Schemas['ProctoringVideoStatus'];

export type InstanceDetailRead = Schemas['InstanceDetailRead'];
export type StepRead = Schemas['StepRead'];
export type WorkflowInstanceStatus = Schemas['WorkflowInstanceStatus'];
export type WorkflowStepStatus = Schemas['WorkflowStepStatus'];
export type AdvanceRequest = Schemas['AdvanceRequest'];

export type WorkflowTemplateRead = Schemas['app__modules__workflows__schemas__TemplateRead'];
export type WorkflowTemplateCreate = Schemas['app__modules__workflows__schemas__TemplateCreate'];
export type WorkflowTemplateUpdate = Schemas['app__modules__workflows__schemas__TemplateUpdate'];
export type WorkflowTemplateStatus = Schemas['WorkflowTemplateStatus'];
export type TemplateDetailRead = Schemas['TemplateDetailRead'];
export type BlockRead = Schemas['BlockRead'];
export type BlockDefinition = Schemas['BlockDefinition'];
export type BlocksReplaceRequest = Schemas['BlocksReplaceRequest'];
export type BlockType = Schemas['BlockType'];
export type ExecutionMode = Schemas['ExecutionMode'];

export type EvaluationCreate = Schemas['EvaluationCreate'];
export type EvaluationRead = Schemas['EvaluationRead'];
export type Recommendation = Schemas['Recommendation'];
/** No generado del OpenAPI estático: endpoint nuevo
 * `/api/v1/candidates/{id}/interview-evaluations`, tipado a mano hasta la
 * próxima regen. */
export interface CandidateInterviewEvaluationRead {
  id: string;
  interview_id: string;
  interview_kind: InterviewKind;
  interview_scheduled_at: string;
  evaluator_id: string;
  scores: Record<string, number>;
  overall_score: string;
  recommendation: Recommendation;
  strengths: string | null;
  weaknesses: string | null;
  comments: string | null;
  created_at: string;
}

export type MessageTemplateRead = Schemas['app__modules__messaging__schemas__TemplateRead'];
export type MessageTemplateCreate = Schemas['app__modules__messaging__schemas__TemplateCreate'];
export type MessageTemplateUpdate = Schemas['app__modules__messaging__schemas__TemplateUpdate'];
export type EmailDesign = Schemas['EmailDesign'];

export type RuleRead = Schemas['RuleRead'];
export type RuleCreate = Schemas['RuleCreate'];
export type RuleUpdate = Schemas['RuleUpdate'];
export type RuleEventType = Schemas['RuleEventType'];
export type RuleOutcome = Schemas['RuleOutcome'];
export type ExecutionLogRead = Schemas['ExecutionLogRead'];
export type ConditionField = Schemas['ConditionField'];
export type ConditionLeaf = Schemas['ConditionLeaf'];
export type ConditionGroup = Schemas['ConditionGroup'];
export type TransitionStateAction = Schemas['TransitionStateAction'];
export type AdvanceWorkflowAction = Schemas['AdvanceWorkflowAction'];
export type AnalyzeCvAction = Schemas['AnalyzeCvAction'];
export type SendMessageAction = Schemas['SendMessageAction'];
export type RuleAction = TransitionStateAction | AdvanceWorkflowAction | AnalyzeCvAction | SendMessageAction;
export type RuleCondition = ConditionLeaf | ConditionGroup;

export type RankingRead = Schemas['RankingRead'];
export type RankingEntry = Schemas['RankingEntry'];
export type RankingWeights = Schemas['RankingWeights'];
export type SnapshotRead = Schemas['SnapshotRead'];
export type SnapshotEntryRead = Schemas['SnapshotEntryRead'];

export type AuditLogRead = Schemas['AuditLogRead'];
export type AuditActorType = Schemas['AuditActorType'];

export type ExchangeResponse = Schemas['ExchangeResponse'];
export type PsychometricView = Schemas['PsychometricView'];
export type TechnicalExamView = Schemas['TechnicalExamView'];
export type SubmitAnswersRequest = Schemas['SubmitAnswersRequest'];
export type SubmitAnswersResponse = Schemas['SubmitAnswersResponse'];
export type SubmitExamAnswersRequest = Schemas['SubmitExamAnswersRequest'];
export type SubmitExamAnswersResponse = Schemas['SubmitExamAnswersResponse'];
export type ReportEventsRequest = Schemas['ReportEventsRequest'];
export type SessionStartResponse = Schemas['SessionStartResponse'];

/** Página genérica del backend (`Page_X_`). */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages?: number | null;
}
