import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { EvidenceCamera } from './EvidenceCamera'

const stopTrack = vi.fn()
const getUserMedia = vi.fn()

class FakeRecorder {
  state = 'inactive'
  mimeType = 'video/webm;codecs=vp9'
  ondataavailable: ((event: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  start() {
    this.state = 'recording'
  }
  stop() {
    this.state = 'inactive'
    this.ondataavailable?.({ data: new Blob(['clip']) })
    this.onstop?.()
  }
}

async function open(mode: 'photo' | 'video') {
  const onCapture = vi.fn()
  const view = render(
    <EvidenceCamera mode={mode} maxSeconds={3} onCapture={onCapture} onClose={vi.fn()} />,
  )
  await act(async () => {})
  const video = view.container.querySelector('video')
  if (video) fireEvent.loadedMetadata(video)
  return { onCapture, ...view }
}

beforeEach(() => {
  vi.clearAllMocks()
  getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] })
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } })
  vi.stubGlobal('MediaRecorder', FakeRecorder)
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('EvidenceCamera', () => {
  it('opens the camera without the microphone and releases it when closed', async () => {
    const { unmount } = await open('photo')
    expect(getUserMedia.mock.calls[0][0]).not.toHaveProperty('audio')
    expect(screen.getByRole('button', { name: 'Take photo' })).toBeEnabled()
    unmount()
    expect(stopTrack).toHaveBeenCalled()
  })

  it('explains a blocked camera', async () => {
    getUserMedia.mockRejectedValue(new DOMException('', 'NotAllowedError'))
    render(<EvidenceCamera mode="photo" maxSeconds={3} onCapture={vi.fn()} onClose={vi.fn()} />)
    expect(await screen.findByText(/camera access is blocked/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Take photo' })).toBeDisabled()
  })

  it('stops recording at the limit and hands over a file the API accepts', async () => {
    const { onCapture } = await open('video')
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: 'Start recording' }))
    act(() => void vi.advanceTimersByTime(3500))
    const [file, duration] = onCapture.mock.calls[0]
    expect(file.type).toBe('video/webm')
    expect(file.name).toMatch(/\.webm$/)
    expect(duration).toBeLessThanOrEqual(3)
  })
})
