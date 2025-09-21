import { get, post, put, del, patch } from '@/utils/http'

export interface ShootingPlanDTO {
  id: number
  scenes_title: string
  time_period: string
  interior_or_exterior: string
  shooting_date?: string
  shooting_time?: string
  shooting_location?: string
  created_at?: string
  project_id: number
  project_title?: string
  lenses_count: number
  first_lens_image?: string
}

export interface CreatePlanRequest {
  scenes_title?: string
  time_period?: string
  interior_or_exterior?: string
  shooting_date?: string
  shooting_time?: string
  shooting_location?: string
}

export interface LensDTO {
  id: number
  order_index: number
  lens_no: string
  name?: string
  description?: string
  storyboard_image?: string
  reference_image?: string
  scenery?: 'ECU' | 'CU' | 'MCU' | 'MCS' | 'MS' | 'MFS' | 'MLS' | 'LS' | 'ELS'
  duration_seconds?: number
  content?: string
  remark?: string
  scenario_expectations?: string
  sound?: string
  camera_angle?: 'EYE' | 'HIGH' | 'LOW' | 'DUTCH' | 'OTS' | 'BIRD'
  movement_mirror?: 'STATIC' | 'PAN' | 'TILT' | 'TRUCK' | 'PEDESTAL' | 'DOLLY' | 'ZOOM' | 'FOLLOW' | 'PULL_BACK' | 'ARC' | 'TRACKING'
  camera_support?: 'TRIPOD' | 'DOLLY' | 'HANDHELD' | 'GIMBAL' | 'DRONE' | 'CRANE'
  focal_length?: number
  shooting_plan_id: number
  created_at?: string
}

export const getProjectPlans = (projectId: number) =>
  get<{ code: number; data: ShootingPlanDTO[] }>(`/slens/api/projects/${projectId}/plans`)

export const createProjectPlan = (projectId: number, planData: CreatePlanRequest) =>
  post<{ code: number; data: ShootingPlanDTO; message: string }>(`/slens/api/projects/${projectId}/plans`, planData)

export const getPlanLenses = (planId: number) =>
  get<{ code: number; data: LensDTO[] }>(`/slens/api/plans/${planId}/lenses`)

export const createLens = (payload: Partial<LensDTO>) =>
  post<{ code: number; data: LensDTO; message: string }>(`/slens/api/lenses`, payload)

export const patchLens = (lensId: number, payload: Partial<LensDTO>) =>
  patch<{ code: number; data: LensDTO; message: string }>(`/slens/api/lenses/${lensId}`, payload)

export const deleteLens = (lensId: number) =>
  del<{ code: number; message: string }>(`/slens/api/lenses/${lensId}`)

export const updateProjectPlan = (projectId: number, planId: number, planData: CreatePlanRequest) =>
  put<{ code: number; data: ShootingPlanDTO; message: string }>(`/slens/api/projects/${projectId}/plans/${planId}`, planData)

export const deleteProjectPlan = (projectId: number, planId: number) =>
  del<{ code: number; message: string }>(`/slens/api/projects/${projectId}/plans/${planId}`)

export interface LensOrderUpdate {
  lens_id: number
  order_index: number
  lens_no: string
}

export interface BatchUpdateLensOrderRequest {
  plan_id: number
  lens_updates: LensOrderUpdate[]
}

export const batchUpdateLensOrder = (payload: BatchUpdateLensOrderRequest) =>
  post<{ code: number; message: string }>(`/slens/api/lenses/batch_update_order`, payload)

