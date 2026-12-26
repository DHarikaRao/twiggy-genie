
import { useState } from 'react'
import OrderPanel from './OrderPanel'
import './App.css'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  'http://localhost:8000'
).replace(/\/$/, '')

const suggestions = [
  {
    icon: '🥗',
    title: 'Find something healthy',
    description: 'Fresh, nutritious meals within my budget.',
    prompt: 'Find healthy vegetarian meals under ₹300.',
  },
  {
    icon: '🍽️',
    title: 'Discover restaurants',
    description: 'Explore popular restaurants and their menus.',
    prompt: 'Show me popular restaurants in Hyderabad and their best dishes.',
  },
  {
    icon: '🌶️',
    title: 'Something less spicy',
    description: 'Find tasty food with mild spice levels.',
    prompt: 'Find delicious dishes with low spice levels.',
  },
  {
    icon: '🛒',
    title: 'Explore my cart',
    description: 'Check what is currently in your cart.',
    prompt: 'Show me my current cart.',
  },
]

function App() {
  const [token, setToken] = useState('')
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState([])
  const [toolTrace, setToolTrace] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [connected, setConnected] = useState(false)

  const sendMessage = async (text = message) => {
    const cleanMessage = text.trim()

    if (!cleanMessage || loading) return

    if (!token.trim()) {
      setError('Please enter your evaluation token before chatting.')
      return
    }

    setError('')
    setToolTrace([])
    setMessage('')

    const updatedMessages = [
      ...messages,
      { role: 'user', content: cleanMessage },
    ]

    setMessages(updatedMessages)
    setLoading(true)

    try {
      const response = await fetch(`${API_BASE_URL}/api/agent/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token.trim()}`,
        },
        body: JSON.stringify({
          message: cleanMessage,
          history: messages
            .slice(-8)
            .filter(
              (item) =>
                ['user', 'model'].includes(item.role) &&
                typeof item.content === 'string' &&
                item.content.trim().length > 0,
            )
            .map((item) => ({
              role: item.role,
              content: item.content.slice(-12000),
            })),
        }),
      })

      const data = await response.json().catch(() => ({}))

      if (!response.ok) {
        if (response.status === 401) {
          throw new Error(
            'Your evaluation token is invalid or expired. Generate a fresh token and try again.',
          )
        }

        const detail = data.detail
        const detailMessage =
          typeof detail === 'string'
            ? detail
            : Array.isArray(detail)
              ? detail
                  .map((item) =>
                    typeof item === 'string'
                      ? item
                      : item?.msg || JSON.stringify(item),
                  )
                  .join('; ')
              : detail && typeof detail === 'object'
                ? detail.message || JSON.stringify(detail)
                : ''

        throw new Error(
          detailMessage ||
            `The agent request failed (HTTP ${response.status}). Please try again.`,
        )
      }

      if (!data.reply) {
        throw new Error('The agent returned an empty response. Please try again.')
      }

      setMessages((current) => [
        ...current,
        { role: 'model', content: data.reply },
      ])

      setToolTrace(data.tool_trace || [])
      setConnected(true)
    } catch (err) {
      setMessages((current) =>
        current.filter(
          (item, index) =>
            !(index === current.length - 1 &&
              item.role === 'user' &&
              item.content === cleanMessage),
        ),
      )
      setMessage(cleanMessage)
      setError(
        err.message ||
          'Unable to connect to Twiggy Genie. Please check your connection.',
      )
    } finally {
      setLoading(false)
    }
  }

  const startNewConversation = () => {
    if (loading) return
    setMessages([])
    setToolTrace([])
    setMessage('')
    setError('')
  }

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      sendMessage()
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">🌿</div>
          <div>
            <h1>Twiggy Genie</h1>
            <span>YOUR AI FOOD COMPANION</span>
          </div>
        </div>

        <button
          className="new-chat"
          type="button"
          onClick={startNewConversation}
        >
          <span>＋</span> New conversation
        </button>

        <div className="sidebar-section">
          <p className="section-label">YOUR SPACE</p>
          <button className="nav-item active" type="button">
            <span>◇</span> Discover food
          </button>
          <button
            className="nav-item"
            type="button"
            onClick={() => sendMessage('Show me my current cart.')}
          >
            <span>🛒</span> Your cart
          </button>
        </div>

        <div className="sidebar-bottom">
          <div className="help-card">
            <span className="help-icon">✦</span>
            <p>Food decisions made easy.</p>
            <span>Just tell Genie what you're craving.</span>
          </div>

          <div className="profile">
            <div className="avatar">G</div>
            <div className="profile-info">
              <strong>Evaluation user</strong>
              <span>Authenticated food assistant</span>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="mobile-brand">
            <span>🌿</span> Twiggy Genie
          </div>

          <div className="breadcrumb">
            Workspace <span>/</span> Discover food
          </div>

          <div className="topbar-right">
            <span className="connection-status">
              <span
                className="status-dot"
                style={{
                  background: connected ? '#4c9b62' : '#d49c45',
                }}
              />
              {connected ? 'Agent responded' : 'Ready to connect'}
            </span>
          </div>
        </header>

        <section className="chat-area">
          <div className="welcome-content">
            {messages.length === 0 ? (
              <>
                <div className="welcome-mark">🌿</div>
                <div className="eyebrow">
                  YOUR PERSONAL AI FOOD ASSISTANT
                </div>

                <h2>
                  Good food.
                  <br />
                  <span>Zero guesswork.</span>
                </h2>

                <p className="welcome-description">
                  Tell me what you're craving, and I'll help you discover
                  restaurants, explore verified menus, and build your order.
                </p>

                <div className="suggestion-heading">
                  <span>✧</span> WHAT CAN I HELP YOU WITH?
                </div>

                <div className="suggestion-grid">
                  {suggestions.map((suggestion) => (
                    <button
                      className="suggestion-card"
                      type="button"
                      key={suggestion.title}
                      onClick={() => sendMessage(suggestion.prompt)}
                      disabled={loading}
                    >
                      <span className="suggestion-icon">
                        {suggestion.icon}
                      </span>
                      <span className="suggestion-title">
                        {suggestion.title}
                      </span>
                      <span className="suggestion-description">
                        {suggestion.description}
                      </span>
                      <span className="suggestion-arrow">↗</span>
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <div className="conversation">
                <div className="conversation-heading">
                  <div>
                    <div className="eyebrow">YOUR CONVERSATION</div>
                    <h2 className="conversation-title">Let's find your food.</h2>
                  </div>
                  <button
                    className="clear-chat"
                    type="button"
                    onClick={startNewConversation}
                    disabled={loading}
                  >
                    New chat
                  </button>
                </div>

                {messages.map((item, index) => (
                  <div
                    className={`chat-message ${item.role === 'user' ? 'user-message' : 'assistant-message'}`}
                    key={`${index}-${item.role}`}
                  >
                    <div className="message-label">
                      {item.role === 'user' ? 'YOU' : 'TWIGGY GENIE'}
                    </div>
                    <div className="message-content">{item.content}</div>
                  </div>
                ))}

                {loading && (
                  <div className="chat-message assistant-message">
                    <div className="message-label">TWIGGY GENIE</div>
                    <div className="message-content loading-message">
                      Genie is thinking and checking the ordering system...
                    </div>
                  </div>
                )}

                {toolTrace.length > 0 && (
                  <div className="tool-trace">
                    <strong>Agent activity</strong>
                    <div className="tool-list">
                      {toolTrace.map((tool, index) => (
                        <span className="tool-chip" key={`${tool.tool}-${index}`}>
                          ✓ {tool.tool}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {error && (
              <div className="error-message" role="alert">
                {error}
              </div>
            )}

            <div className="token-panel">
              <label htmlFor="evaluation-token">
                EVALUATION ACCESS TOKEN
              </label>
              <input
                id="evaluation-token"
                type="password"
                value={token}
                onChange={(event) => setToken(event.target.value)}
                placeholder="Paste your evaluation JWT token"
                autoComplete="off"
              />
              <span>
                Your token stays in this browser session and is not saved to
                local storage.
              </span>
            </div>

            <OrderPanel
              key={token.trim()}
              token={token}
              apiBaseUrl={API_BASE_URL}
            />

            <div className="composer">
              <textarea
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Tell Genie what you'd like to eat..."
                rows={2}
                aria-label="Message Twiggy Genie"
                disabled={loading}
              />

              <div className="composer-footer">
                <span className="composer-hint">
                  ✦ Enter to send · Shift + Enter for a new line
                </span>

                <button
                  className="send-button"
                  type="button"
                  onClick={() => sendMessage()}
                  disabled={loading || !message.trim()}
                  aria-label="Send message"
                >
                  {loading ? '…' : '↑'}
                </button>
              </div>
            </div>

            <p className="disclaimer">
              Menu availability and dietary restrictions are checked through
              the ordering system. Orders require your explicit confirmation.
            </p>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
