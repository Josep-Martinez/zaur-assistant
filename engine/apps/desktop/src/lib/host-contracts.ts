/** Host-to-renderer contracts shared by the browser renderer and native shell. */
export type ChallengeOutcome = 'done' | 'failed' | 'closed' | 'timeout' | 'refused' | 'error'

export interface MachineProfile {
  ageDays: number | null
  arch: string
  locale: string
  platform: NodeJS.Platform
  release: string
  username: string
}

/** Host presence snapshot; null idle time means the host cannot report it. */
export interface PresenceSnapshot {
  system: boolean
  idleSeconds: null | number
  locked: boolean
  suspended: boolean
  seq: number
  sampledAt: number
}
