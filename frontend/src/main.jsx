import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, CalendarDays, CircleHelp, GitCompareArrows, LayoutDashboard, RefreshCw, Search, ShieldCheck, Users } from 'lucide-react';
import './styles.css';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';
async function get(path) {
  const response = await fetch(`${API}${path}`);
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Request failed');
  return data;
}

function App() {
  const [players, setPlayers] = useState([]);
  const [teams, setTeams] = useState([]);
  const [search, setSearch] = useState('');
  const [dataInfo, setDataInfo] = useState({});
  const [tab, setTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [games, setGames] = useState([]);
  const [gameMessage, setGameMessage] = useState('');
  const [first, setFirst] = useState('');
  const [second, setSecond] = useState('');
  const [comparison, setComparison] = useState(null);
  const [compareError, setCompareError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const [playerData, teamData] = await Promise.all([get('/api/players'), get('/api/teams')]);
      setPlayers(playerData.items || []);
      setTeams(teamData.items || []);
      if ((playerData.items || []).length > 1) {
        setFirst(String(playerData.items[0].id));
        setSecond(String(playerData.items[1].id));
      }
      setDataInfo({
        season: playerData.season,
        source: playerData.source,
        warning: playerData.warning,
        directoryPageSize: playerData.directory_page_size,
        nextCursor: playerData.next_cursor,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const fetchGames = async () => {
    setGameMessage('Loading scoreboard…');
    try {
      const data = await get('/api/games/live');
      setGames(data.items || []);
      setGameMessage(`${(data.items || []).length} games · ${data.source}`);
    } catch (err) {
      setGames([]);
      setGameMessage(err.message);
    }
  };

  useEffect(() => { load(); fetchGames(); }, []);

  const visiblePlayers = useMemo(() => {
    const term = search.trim().toLowerCase();
    return players.filter(player =>
      `${player.name} ${player.team} ${player.team_name} ${player.position}`.toLowerCase().includes(term)
    );
  }, [players, search]);

  const compare = async () => {
    setCompareError('');
    setComparison(null);
    try {
      const result = await get(`/api/players/compare?first=${first}&second=${second}`);
      setComparison(result);
    } catch (err) {
      setCompareError(err.message);
    }
  };

  const nav = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'players', label: 'Players', icon: Users },
    { id: 'compare', label: 'Compare', icon: GitCompareArrows },
    { id: 'teams', label: 'Teams', icon: ShieldCheck },
  ];

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Activity size={21}/></div><div><b>COURTVISION</b><small>NBA ANALYTICS</small></div></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{nav.map(item => <button key={item.id} className={`nav-item ${tab === item.id ? 'active' : ''}`} onClick={() => setTab(item.id)}><item.icon size={18}/>{item.label}</button>)}</nav>
      <div className="sidebar-bottom"><div className="status-dot"/><span>Analytics workspace</span><div className="version">v2.0.0</div></div>
    </aside>

    <main className="main">
      <header className="topbar">
        <div><div className="eyebrow">BASKETBALL INTELLIGENCE / NBA</div><h1>{nav.find(item => item.id === tab)?.label}</h1></div>
        <div className="top-actions"><span className="season-pill">{dataInfo.season || 'NBA'} · BALLDONTLIE FREE</span><button className="icon-btn" onClick={load} title="Refresh data"><RefreshCw size={17}/></button></div>
      </header>

      {error && <div className="alert">{error}</div>}
      {loading ? <div className="loading">Loading CourtVision…</div> : <>
        {tab === 'overview' && <>
          <section className="welcome"><div><div className="eyebrow light">YOUR NBA CONTROL CENTER</div><h2>See the game<br/><em>through the numbers.</em></h2><p>Explore real NBA player profiles, teams, and game schedules.</p></div><div className="welcome-ball">🏀</div></section>

          <div className="stat-grid">
            <Stat label="PLAYER PROFILES LOADED" value={players.length} note="BALLDONTLIE directory page" icon={Users}/>
            <Stat label="NBA TEAMS" value={teams.length} note="Official team directory" icon={ShieldCheck}/>
            <Stat label="PLAYER STATS" value="Unavailable" note="Not included in free API tier" icon={CircleHelp}/>
            <Stat label="DATA PROVIDER" value="BALLDONTLIE" note="Free API connection" icon={Activity}/>
          </div>

          <div className="content-grid">
            <section className="panel wide"><div className="panel-head"><div><h3>Player directory preview</h3><p>Real player profile information · no fabricated statistics</p></div><button className="text-button" onClick={() => setTab('players')}>View players ↗</button></div><PlayerTable items={players.slice(0, 6)}/></section>
            <section className="panel"><div className="panel-head"><div><h3>NBA scoreboard</h3><p>BALLDONTLIE game schedule and scores</p></div><button className="icon-btn small" onClick={fetchGames}><RefreshCw size={15}/></button></div><GameList games={games} message={gameMessage}/><div className="source-note">{gameMessage}</div></section>
          </div>
          <section className="panel notice-panel"><div className="panel-head"><div><h3>Free-plan data availability</h3><p>What CourtVision can currently retrieve</p></div></div><p>Player profiles, team information, and game schedules are live API data. Player box-score statistics, season averages, standings, and win-probability endpoints require higher BALLDONTLIE tiers, so CourtVision does not display invented PPG, RPG, or team ratings.</p></section>
        </>}

        {tab === 'players' && <section className="panel table-panel">
          <div className="panel-head"><div><h3>Player database</h3><p>Search the loaded BALLDONTLIE player directory page</p></div><div className="controls"><div className="search"><Search size={16}/><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search player or team"/></div></div></div>
          <PlayerTable items={visiblePlayers}/>
          <div className="source-note">Showing up to {dataInfo.directoryPageSize || players.length} player profiles from the free API. Statistical fields are not available on this plan.</div>
        </section>}

        {tab === 'compare' && <section className="panel">
          <div className="panel-head"><div><h3>Player profile comparison</h3><p>Compare available biographical details. Statistical comparisons require a paid stats endpoint.</p></div></div>
          <div className="compare-controls">
            <label>PLAYER ONE<select value={first} onChange={event => setFirst(event.target.value)}>{players.map(player => <option key={player.id} value={player.id}>{player.name}</option>)}</select></label>
            <div className="versus">VS</div>
            <label>PLAYER TWO<select value={second} onChange={event => setSecond(event.target.value)}>{players.map(player => <option key={player.id} value={player.id}>{player.name}</option>)}</select></label>
            <button className="primary" onClick={compare} disabled={!first || !second || first === second}>Compare profiles</button>
          </div>
          {compareError && <div className="alert">{compareError}</div>}
          {comparison && <div className="compare-cards">{comparison.players.map(player => <div className="compare-card" key={player.id}><div className="player-avatar">{initials(player.name)}</div><h2>{player.name}</h2><span>{player.team_name}</span><div className="profile-facts"><Fact label="Position" value={player.position}/><Fact label="Height" value={player.height}/><Fact label="Weight" value={player.weight}/><Fact label="College" value={player.college}/><Fact label="Country" value={player.country}/><Fact label="Draft year" value={player.draft_year || '—'}/></div></div>)}</div>}
        </section>}

        {tab === 'teams' && <section className="panel table-panel">
          <div className="panel-head"><div><h3>NBA team directory</h3><p>Official team names, conferences, and divisions</p></div></div>
          <TeamTable items={teams}/>
          <div className="source-note">Team standings and season averages are not included in the BALLDONTLIE free plan.</div>
        </section>}

        <footer>COURTVISION <span>Built for learning, analysis, and basketball conversations.</span><span>Player profiles, teams, and games supplied by BALLDONTLIE.</span></footer>
      </>}
    </main>
  </div>;
}

function initials(name = '') { return name.split(' ').map(part => part[0]).slice(0, 2).join(''); }
function Stat({ label, value, note, icon: Icon }) { return <div className="stat-card"><div className="stat-top"><span>{label}</span><Icon size={18}/></div><strong className={String(value).length > 10 ? 'small-stat-value' : ''}>{value}</strong><small>{note}</small></div>; }
function Fact({ label, value }) { return <div className="fact"><small>{label}</small><b>{value || '—'}</b></div>; }
function PlayerTable({ items }) {
  return <div className="table-scroll"><table><thead><tr><th>PLAYER</th><th>TEAM</th><th>POSITION</th><th>HEIGHT</th><th>COLLEGE</th><th>COUNTRY</th></tr></thead><tbody>{items.map(player => <tr key={player.id}><td><div className="player-cell"><div className="mini-avatar">{initials(player.name)}</div><b>{player.name}</b></div></td><td><span className="team-chip">{player.team}</span></td><td>{player.position}</td><td>{player.height}</td><td>{player.college}</td><td>{player.country}</td></tr>)}</tbody></table>{!items.length && <div className="empty">No players found in the loaded directory page.</div>}</div>;
}
function TeamTable({ items }) {
  return <div className="table-scroll"><table><thead><tr><th>TEAM</th><th>ABBREVIATION</th><th>CONFERENCE</th><th>DIVISION</th><th>CITY</th></tr></thead><tbody>{items.map(team => <tr key={team.id}><td><b>{team.name}</b></td><td><span className="team-chip">{team.code}</span></td><td>{team.conference}</td><td>{team.division}</td><td>{team.city}</td></tr>)}</tbody></table>{!items.length && <div className="empty">No teams returned.</div>}</div>;
}
function GameList({ games, message }) {
  if (!games.length) return <div className="empty">{message || 'No games returned for today.'}</div>;
  return <div className="game-list">{games.slice(0, 6).map(game => <div className="game-row" key={game.id}><div><b>{game.away.abbreviation}</b><small>{game.away.name}</small></div><strong>{game.away.score ?? '—'} <i>:</i> {game.home.score ?? '—'}</strong><div className="home-team"><b>{game.home.abbreviation}</b><small>{game.status}</small></div></div>)}</div>;
}

createRoot(document.getElementById('root')).render(<App/>);
