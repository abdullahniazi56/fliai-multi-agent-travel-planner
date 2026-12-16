
import { useEffect, useState } from "react";
import {
  Plane, Hotel, Map, MapPin, Send, Sparkles, Home, Compass,
  Heart, Settings, Crown, ChevronRight, Sun, Moon, Download,
  CalendarDays, Menu, X, Clock3, ArrowUpRight, Globe2,
  LoaderCircle, CheckCircle2, Wallet, Luggage, WandSparkles
} from "lucide-react";
import "./App.css";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// FastAPI backend (api.py)
const API_URL = "http://localhost:8000";

const suggestions = [
  { label: "Weekend in Istanbul", icon: "🌆" },
  { label: "Family trip to Dubai", icon: "🌴" },
  { label: "Islamabad to London", icon: "✈️" },
  { label: "Explore Japan", icon: "🗻" },
  { label: "Budget trip to Thailand", icon: "🏝️" },
];

const features = [
  {
    title: "Find Flights",
    description: "Explore flight information",
    icon: Plane,
    color: "blue",
    target: "flights",
  },
  {
    title: "Discover Hotels",
    description: "Find stays for your budget",
    icon: Hotel,
    color: "pink",
    target: "hotels",
  },
  {
    title: "AI Itinerary",
    description: "Your personalized travel plan",
    icon: Map,
    color: "cyan",
    target: "itinerary",
  },
];

function App() {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [darkMode, setDarkMode] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeNav, setActiveNav] = useState("New Trip");
  const [notice, setNotice] = useState("");
  const [results, setResults] = useState(null);

  useEffect(() => {
    document.title = "Fliai — AI Travel Planner";
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();

    if (!query.trim() || loading) return;

    setLoading(true);
    setNotice("");
    setResults(null);

    // Loading, results and errors all appear in the Travel Studio section below
    document.querySelector(".travel-section")?.scrollIntoView({ behavior: "smooth" });

    try {
      const response = await fetch(`${API_URL}/api/plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: query }),
      });

      if (!response.ok) {
        throw new Error(`Server error: ${response.status}`);
      }

      const data = await response.json();
      // The guardrail rejected the request: show its reason instead of results
      if (data.allowed === false) {
        setNotice(data.guardrail_reason || "This request is not about travel.");
      } else {
        setResults(data);
      }

    } catch (error) {
      setNotice(`Could not plan the trip: ${error.message}`);

    } finally {
      setLoading(false);
    }
  }

  function chooseSuggestion(text) {
    setQuery(text);
    setNotice("");
  }

  function handleFeature(target) {
    const prompts = {
      flights: "Find flights for my trip",
      hotels: "Find hotels for my trip",
      itinerary: "Create a personalized travel itinerary",
    };

    setQuery((previous) => previous || prompts[target]);
    document.getElementById("trip-search")?.focus();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function exportPlan() {
    if (!results) {
      setNotice("Generate a travel plan before exporting it.");
      return;
    }

    const file = new Blob([JSON.stringify(results, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = "fliai-travel-plan.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className={`fliai-app ${darkMode ? "dark" : "light"}`}>
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Plane size={25} /></div>
          <div>
            <span className="brand-name">Fli<span>ai</span></span>
            <span className="brand-subtitle">AI Travel Planner</span>
          </div>
          <button
            className="icon-button sidebar-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <div className="sidebar-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {[
            { label: "New Trip", icon: Home },
            { label: "My Trips", icon: Luggage },
            { label: "Explore", icon: Compass },
            { label: "Saved Places", icon: Heart },
            { label: "Settings", icon: Settings },
          ].map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-link ${activeNav === label ? "active" : ""}`}
              onClick={() => {
                setActiveNav(label);
                setSidebarOpen(false);
                if (label !== "New Trip") {
                  setNotice(
                    `${label} section selected. Additional functionality can be added next.`
                  );
                } else {
                  setNotice("");
                }
              }}
            >
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {label === "New Trip" && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>

        <div className="sidebar-spacer" />

        <div className="upgrade-card">
          <div className="upgrade-icon"><Crown size={21} /></div>
          <div className="upgrade-title">Your next adventure awaits</div>
          <p>Discover smarter ways to plan your perfect trip.</p>
          <button
            className="upgrade-button"
            onClick={() =>
              setNotice("Pro features can be enabled when you're ready.")
            }
          >
            Explore Pro <ArrowUpRight size={16} />
          </button>
          <div className="upgrade-glow" />
        </div>

        <div className="profile">
          <div className="profile-avatar">A</div>
          <div className="profile-info">
            <strong>Abdullah Niazi</strong>
            <span>Travel explorer</span>
          </div>
          <ChevronRight size={18} className="profile-arrow" />
        </div>
      </aside>

      {sidebarOpen && (
        <button
          className="sidebar-backdrop"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={21} />
            </button>
            <div className="breadcrumbs">
              <span>Workspace</span>
              <span className="breadcrumb-slash">/</span>
              <strong>{activeNav}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <div className="live-badge">
              <span className="live-dot" /> AI ASSISTANT
            </div>
            <button
              className="theme-toggle"
              onClick={() => setDarkMode((current) => !current)}
              aria-label="Toggle theme"
              title="Toggle light and dark mode"
            >
              {darkMode ? <Sun size={17} /> : <Moon size={17} />}
              <span>{darkMode ? "Dark" : "Light"}</span>
            </button>
          </div>
        </header>

        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <Sparkles size={14} />
              <span>YOUR PERSONAL AI TRAVEL COMPANION</span>
            </div>

            <h1>
              Discover Your
              <br />
              Next <span className="gradient-text">Adventure.</span>
            </h1>

            <p className="hero-description">
              Plan extraordinary journeys, discover incredible stays,
              and turn your travel dreams into a beautifully planned trip.
            </p>

            <div className="hero-stats">
              <div className="hero-stat">
                <Globe2 size={17} />
                <span>Explore anywhere</span>
              </div>
              <span className="stat-divider" />
              <div className="hero-stat">
                <Sparkles size={17} />
                <span>Personalized plans</span>
              </div>
            </div>
          </div>

          <div className="hero-art" aria-hidden="true">
            <div className="art-orbit orbit-one" />
            <div className="art-orbit orbit-two" />
            <div className="art-sun" />
            <div className="art-mountain mountain-back" />
            <div className="art-mountain mountain-front" />
            <div className="art-cloud cloud-one" />
            <div className="art-cloud cloud-two" />
            <div className="art-plane">
              <Plane size={77} strokeWidth={1.1} />
            </div>
            <div className="art-star star-one">✦</div>
            <div className="art-star star-two">✧</div>
            <div className="art-caption">The world<br />is waiting.</div>
            <div className="art-coordinates">35° 41′ N · 139° 41′ E</div>
          </div>
        </section>

        <section className="search-section">
          <form className="search-panel" onSubmit={handleSubmit}>
            <div className="search-pin"><MapPin size={23} /></div>
            <div className="search-input-wrap">
              <label htmlFor="trip-search">WHERE TO NEXT?</label>
              <input
                id="trip-search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Describe your dream trip..."
              />
              <span className="input-hint">
                e.g. Plan a 5-day trip to Tokyo with flights and hotels
              </span>
            </div>
            <button
              type="submit"
              className="plan-button"
              disabled={loading || !query.trim()}
            >
              {loading ? (
                <LoaderCircle size={19} className="spin" />
              ) : (
                <Send size={18} />
              )}
              <span>{loading ? "Planning..." : "Plan my trip"}</span>
              {!loading && <ArrowUpRight size={17} />}
            </button>
          </form>

          <div className="suggestion-row">
            <span className="suggestion-label">Get inspired</span>
            {suggestions.map((item, index) => (
              <button
                key={item.label}
                className="suggestion-chip"
                style={{ "--chip-index": index }}
                onClick={() => chooseSuggestion(item.label)}
              >
                <span>{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        </section>

        <section className="feature-grid">
          {features.map(({ title, description, icon: Icon, color, target }, i) => (
            <button
              className={`feature-card feature-${color}`}
              key={title}
              style={{ "--card-index": i }}
              onClick={() => handleFeature(target)}
            >
              <div className="feature-icon"><Icon size={25} /></div>
              <div className="feature-copy">
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
              <div className="feature-arrow">
                <ChevronRight size={18} />
              </div>
              <div className="feature-shine" />
            </button>
          ))}
        </section>

        <section className="travel-section">
          <div className="section-heading">
            <div className="section-title-group">
              <div className="section-sparkle"><Sparkles size={21} /></div>
              <div>
                <h2>Your Travel Studio</h2>
                <p>Your next great story starts with a destination.</p>
              </div>
            </div>
            <button className="export-button" onClick={exportPlan}>
              <Download size={16} /> Export plan
            </button>
          </div>

          {notice && (
            <div className="notice-banner" role="status">
              <Sparkles size={18} />
              <span>{notice}</span>
              <button onClick={() => setNotice("")} aria-label="Dismiss">
                <X size={16} />
              </button>
            </div>
          )}

          {loading && (
            <div className="loading-banner">
              <div className="loading-orb"><WandSparkles size={24} /></div>
              <div className="loading-copy">
                <strong>Dreaming up your next adventure...</strong>
                <span>Getting everything ready for your journey.</span>
                <div className="loading-track"><span /></div>
              </div>
              <Sparkles className="loading-sparkle" size={23} />
            </div>
          )}

          <div className="results-layout">
            <article className="result-card itinerary-card">
              <div className="result-card-heading">
                <div className="result-heading-icon purple-icon">
                  <Map size={19} />
                </div>
                <div>
                  <h3>Recommended Itinerary</h3>
                  <p>Your journey, thoughtfully planned</p>
                </div>
                <span className="result-heading-arrow">
                  <ChevronRight size={19} />
                </span>
              </div>

              {results?.itinerary ? (
                <div className="result-text markdown">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{results.itinerary}</ReactMarkdown>
                  </div>
              ) : (
                <div className="empty-state">
                  <div className="empty-illustration map-illustration">
                    <MapPin size={32} />
                    <span className="map-route route-a" />
                    <span className="map-route route-b" />
                  </div>
                  <strong>Your story starts here</strong>
                  <p>Submit a travel request to see your personalized itinerary.</p>
                </div>
              )}

              <div className="itinerary-footer">
                <span><CalendarDays size={14} /> Personalized for you</span>
                <span><Sparkles size={14} /> AI assisted</span>
              </div>
            </article>

            <div className="secondary-results">
              <article className="result-card compact-result">
                <div className="result-card-heading">
                  <div className="result-heading-icon blue-icon">
                    <Plane size={19} />
                  </div>
                  <div>
                    <h3>Flight Information</h3>
                    <p>Find your way there</p>
                  </div>
                  <span className="result-heading-arrow">
                    <ChevronRight size={18} />
                  </span>
                </div>
                {results?.flights_result ? (
                  <div className="result-text markdown">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{results.flights_result}</ReactMarkdown>
                  </div>
                ) : (
                  <div className="compact-empty">
                    <Plane size={29} />
                    <p>Flight details will appear here.</p>
                  </div>
                )}
              </article>

              <article className="result-card compact-result">
                <div className="result-card-heading">
                  <div className="result-heading-icon orange-icon">
                    <Hotel size={19} />
                  </div>
                  <div>
                    <h3>Hotel Suggestions</h3>
                    <p>Stay somewhere wonderful</p>
                  </div>
                  <span className="result-heading-arrow">
                    <ChevronRight size={18} />
                  </span>
                </div>
                {results?.hotel_result ? (
                  <div className="result-text markdown">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{results.hotel_result}</ReactMarkdown>
                  </div>
                ) : (
                  <div className="compact-empty">
                    <Hotel size={29} />
                    <p>Hotel recommendations will appear here.</p>
                  </div>
                )}
              </article>

              <article className="result-card compact-result">
                <div className="result-card-heading">
                  <div className="result-heading-icon blue-icon">
                    <Sun size={19} />
                  </div>
                  <div>
                    <h3>Weather Forecast</h3>
                    <p>Know before you go</p>
                  </div>
                  <span className="result-heading-arrow">
                    <ChevronRight size={18} />
                  </span>
                </div>
                {results?.weather_result ? (
                  <div className="result-text markdown">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{results.weather_result}</ReactMarkdown>
                  </div>
                ) : (
                  <div className="compact-empty">
                    <Sun size={29} />
                    <p>Weather details will appear here.</p>
                  </div>
                )}
              </article>
            </div>
          </div>

          <div className="bottom-note">
            <CheckCircle2 size={15} />
            <span>Your personal travel workspace</span>
            <span className="bottom-note-dot">·</span>
            <Clock3 size={14} />
            <span>Ready whenever you are</span>
          </div>
        </section>

        <footer className="footer">
          <span>© 2026 Fliai</span>
          <span>Made for the love of travel <span className="footer-heart">♥</span></span>
        </footer>
      </main>
    </div>
  );
}

export default App;
