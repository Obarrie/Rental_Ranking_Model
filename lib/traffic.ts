/**
 * Weekday traffic multipliers for the stored South Station trip.
 *
 * The ranking model froze commute minutes once. It does not call a traffic
 * service, and this screen does not either. 10:00 is the reference hour
 * (factor 1), so the fitted commute line is unchanged. Any other hour
 * multiplies that stored line, and the displayed minutes, by the factor
 * below. Minutes past the hour use the factor for that hour.
 */
export const REFERENCE_HOUR = 10

export const TRAFFIC_FACTOR_BY_HOUR: readonly number[] = [
  0.72, 0.7, 0.68, 0.68, 0.72, 0.85, 1.05, 1.28, 1.45, 1.22, 1, 0.96, 1.02, 1,
  1.05, 1.18, 1.35, 1.45, 1.3, 1.1, 0.95, 0.88, 0.8, 0.75,
]

export const REFERENCE_LEAVE_TIME = "10:00"

export function trafficFactor(leaveTime: string): number {
  const hour = Number(leaveTime.slice(0, 2))
  if (!Number.isInteger(hour) || hour < 0 || hour > 23) return 1
  return TRAFFIC_FACTOR_BY_HOUR[hour] ?? 1
}
