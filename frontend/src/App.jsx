
import { useState } from 'react'
import './App.css'

const API_URL = "http://127.0.0.1:8001";

function App() {
  const [token, setToken] = useState("");
const [user, setUser] = useState(null);
const [error, setError] = useState("");
  const [isSignup, setIsSignup] = useState(false)

    const handleLogin = async (email, password) => {
  try {
    setError("");

    const response = await fetch(`${API_URL}/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email, password }),
    });

    const data = await response.json();

    if (!response.ok) {
      setError(data.detail || "Login failed");
      return;
    }

    setToken(data.access_token);
    setUser(data);
  } catch {
    setError("Unable to connect to backend");
  }
};
const handleSignup = async (name, email, password) => {
  try {
    setError("");

    const response = await fetch(`${API_URL}/register`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ name, email, password }),
    });

    const data = await response.json();

    if (!response.ok) {
      setError(typeof data.detail === "string"
        ? data.detail
        : "Registration failed");
      return;
    }

    setIsSignup(false);
    alert("Account created successfully!");
  } catch {
    setError("Unable to connect to backend");
  }
};
if (user && token) {
  return (
    <div>
      <h1>AI Meeting Intelligence</h1>
      <h2>Welcome, {user.name}</h2>
      <p>Login Successful!</p>

      <button onClick={() => {
        setToken("");
        setUser(null);
      }}>
        Logout
      </button>
    </div>
  );
}
return (
    <div>
      <h1>AI Meeting Intelligence</h1>
      <p>Turn your meetings into actionable insights.</p>

      <h2>{isSignup ? 'Create Account' : 'Login'}</h2>
{error && <p style={{ color: "red" }}>{error}</p>}
      <form onSubmit={(e) => {
  e.preventDefault();
  const formData = new FormData(e.currentTarget);
  if (isSignup) {
  handleSignup(
    formData.get("name"),
    formData.get("email"),
    formData.get("password")
  );
} else {
  handleLogin(
    formData.get("email"),
    formData.get("password")
  );
}
}}>

        {isSignup && (
         <input name="name" type="text" placeholder="Full Name" required />
        )}

        <br /><br />

        <input name="email" type="email" placeholder="Email Address" required />

        <br /><br />

        <input name="password" type="password" placeholder="Password" required />

        <br /><br />

        <button type="submit">
          {isSignup ? 'Sign Up' : 'Login'}
        </button>

      </form>

      <p>
        {isSignup ? 'Already have an account?' : "Don't have an account?"}
      </p>

      <button onClick={() => setIsSignup(!isSignup)}>
        {isSignup ? 'Login' : 'Sign Up'}
      </button>
    </div>
  )
}

export default App
