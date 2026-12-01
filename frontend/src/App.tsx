import { Sidebar, Toolbar } from './components/Shell'
import { useLaunchTransition } from './components/LaunchOverlay'
import { useRoute } from './lib/hooks'
import Landing from './landing/Landing'
import RouteBuilder from './pages/RouteBuilder'
import RouteResearch from './pages/RouteResearch'
import LiveAnalysis from './pages/LiveAnalysis'
import { ApiGuard } from './components/ApiGuard'
import FeaturedFilm from './pages/FeaturedFilm'
import FilmRoom from './pages/FilmRoom'
import ModelEvaluation from './pages/ModelEvaluation'
import PlayerAnalysis from './pages/PlayerAnalysis'
import SettingsPage from './pages/SettingsPage'
import { useApiOnline } from './components/ApiGuard'
import { AppProvider } from './state/AppContext'

function Workspace({ sub, go, home }: { sub: string; go: (r: string) => void; home: () => void }) {
  const apiOnline = useApiOnline()
  return (
    <AppProvider>
      <div className="flex h-full">
        <Sidebar route={sub === 'featured' ? 'film' : sub} go={go} home={home} />
        <div className="flex min-w-0 flex-1 flex-col">
          {sub !== 'featured' && sub !== 'builder' && sub !== 'research' && sub !== 'live' && <><Toolbar /><div className="border-b border-line px-3 py-1 text-xs text-mute"><button onClick={() => go('featured')} className="hover:text-fg">Featured game film · Beckham vs. Dallas ↗</button></div></>}
          <main className="min-h-0 flex-1 overflow-hidden">
            {sub === 'research' ? <RouteResearch /> : sub === 'live' ? <LiveAnalysis go={go} /> : !apiOnline ? <ApiGuard go={go} /> : sub === 'builder' ? <RouteBuilder /> : sub === 'featured' ? <FeaturedFilm go={go} /> : sub === 'film' ? <FilmRoom /> : sub === 'players' ? <PlayerAnalysis /> : sub === 'evaluation' ? <ModelEvaluation /> : <SettingsPage go={go} />}
          </main>
        </div>
      </div>
    </AppProvider>
  )
}

export default function App() {
  const [route, navigate] = useRoute()
  const { go, Veil } = useLaunchTransition(navigate)
  return (
    <>
      {route.page === 'welcome'
        ? <Landing launch={(origin) => go('/workspace/film', origin)} />
        : <Workspace sub={route.sub} go={(r) => navigate(`/workspace/${r}`)} home={() => go('/')} />}
      {Veil}
    </>
  )
}
