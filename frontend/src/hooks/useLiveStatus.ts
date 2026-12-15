import { useSyncExternalStore } from 'react'
import { getLiveStatus, subscribeToStatus } from '../services/realtime'

export const useLiveStatus = () => useSyncExternalStore(subscribeToStatus, getLiveStatus)
