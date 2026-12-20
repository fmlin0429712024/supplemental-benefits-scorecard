// Sign-in page. Demo users are listed on purpose: this is an authentication stub, not a secret.
export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main className="login">
      <h1>MA Benefit Card · Executive Scorecard</h1>
      <form method="post" action="/api/login">
        <label>Username<input name="username" autoComplete="username" required /></label>
        <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
        {error && <p className="error">Incorrect username or password.</p>}
        <button type="submit">Sign in</button>
      </form>
      <section className="demo">
        <h2>Demo users</h2>
        <table>
          <thead><tr><th>Username</th><th>Role</th><th>Sees</th><th>Password</th></tr></thead>
          <tbody>
            <tr><td><code>david</code></td><td>National Manager</td><td>All states + National</td><td><code>12345</code></td></tr>
            <tr><td><code>eric</code></td><td>Texas Manager</td><td>Texas only</td><td><code>12345</code></td></tr>
          </tbody>
        </table>
        <p>Sign-in is a stub standing in for company SSO. Access rules are real: the server sends each user only the states their role allows.</p>
      </section>
    </main>
  );
}
