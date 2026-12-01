import { useRef, useState } from 'react'
import { api } from '../lib/api'
import { FEATURED_PLAY } from '../lib/featuredPlay'
import { useApp } from '../state/AppContext'

export default function FeaturedFilm({ go }: { go: (page: string) => void }) {
  const app = useApp(), input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false), [error, setError] = useState<string | null>(null)
  async function upload(file?: File) {
    if (!file) return
    setBusy(true); setError(null)
    try {
      const clip = await api.upload(file)
      app.reloadClips(); app.setClip(clip.name); go('film')
    } catch (e) { setError(e instanceof Error ? e.message : 'Upload failed. Please try again.') }
    finally { setBusy(false); if (input.current) input.current.value = '' }
  }
  return <div className="h-full overflow-y-auto p-6 lg:p-10">
    <div className="mx-auto max-w-[1080px]">
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4"><h1 className="text-lg font-medium">Film Room / Featured play</h1><button onClick={() => go('film')} className="text-sm text-mute underline underline-offset-4">Open local footage</button></div>
      <p className="text-sm text-mute">{FEATURED_PLAY.matchup}</p>
      <h2 className="mt-3 max-w-[20ch] text-3xl font-medium tracking-tight">Odell Beckham Jr.’s one-handed touchdown</h2>
      <div className="mt-8 grid gap-10 lg:grid-cols-[3fr_2fr]">
        <div>
          <video src="/demo/play.mp4" poster="/demo/still.jpg" controls playsInline preload="metadata" className="w-full rounded border border-line bg-black" aria-label="OBJ touchdown excerpt" />
          <p className="mt-3 text-xs leading-relaxed text-mute">Local live-play excerpt · NFL/NBC broadcast · <a href={FEATURED_PLAY.watchUrl} target="_blank" rel="noopener noreferrer" className="underline">Original source</a></p>
          <h3 className="mt-8 border-b border-line pb-3 text-sm font-medium">What to look for</h3>
          <ol className="list-decimal space-y-4 pl-5 pt-4 text-sm leading-relaxed text-mute"><li>Follow the receiver from his release through the sideline.</li><li>Observe the defender’s position as the pass arrives.</li><li>Compare camera angles before interpreting distance or speed. Broadcast pans and replay cuts interrupt calibration and tracking.</li></ol>
        </div>
        <div>
          <h3 className="text-lg font-medium">Inspect the actual model output.</h3>
          <p className="mt-4 text-sm leading-relaxed text-mute">Open this excerpt in Film Room to inspect the fine-tuned detector and BoT-SORT tracks, correct team assignments or adjust processing settings.</p>
          <button onClick={() => { app.setClip('NFL_OBJ_Cowboys_2014.mp4'); go('film') }} className="mt-6 mr-3 rounded border border-line2 bg-raised px-4 py-2 text-sm hover:border-mute">Analyze OBJ play →</button>
          <input ref={input} type="file" accept="video/*,.mkv,.webm" className="hidden" aria-label="Upload local game footage" onChange={e => void upload(e.target.files?.[0])}/>
          <button disabled={busy} onClick={() => input.current?.click()} className="mt-6 rounded border border-line2 bg-raised px-4 py-2 text-sm hover:border-mute disabled:opacity-50">{busy ? 'Uploading…' : 'Upload local footage'}</button>
          {error && <p role="alert" className="mt-3 text-sm text-red-400">{error}</p>}
          <div className="mt-8 border-y border-line py-5 text-sm leading-relaxed"><p className="font-medium">Actual inference · Spatial analytics uncalibrated</p><p className="mt-2 text-mute">Detection boxes and tracker-assigned IDs come from the local pipeline. They are not ground-truth identities. Broadcast motion, occlusion and the 640×360 source can cause missed players and broken tracks. No yard distances or speeds are validated.</p></div>
          <p className="mt-5 text-xs leading-relaxed text-dim">The welcome demonstration uses this same excerpt and stored model output. Model evaluation and tracking benchmarks retain their original datasets; they are not evaluation results for this play.</p>
        </div>
      </div>
    </div>
  </div>
}
