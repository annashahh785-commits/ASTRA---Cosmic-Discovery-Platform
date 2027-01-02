(() => {
  const result = document.getElementById("result");
  const fragmentToken = new URLSearchParams(window.location.hash.slice(1)).get("token") || "";
  const verifyButton = document.getElementById("verify");
  const resetTokenInput = document.getElementById("reset-token");
  const resetForm = document.getElementById("reset-form");

  if (fragmentToken) {
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
  }

  if (verifyButton) {
    verifyButton.addEventListener("click", async () => {
      const token = fragmentToken;
      verifyButton.disabled = true;
      try {
        const response = await fetch("/auth/verify-email", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token })
        });
        result.textContent = response.ok
          ? "Email verified. Your ASTRA account is active. Continue to sign in."
          : "This link is invalid or has expired.";
        if (response.ok) {
          const link = document.createElement("a");
          link.href = "/account.html?next=index.html";
          link.textContent = "Sign in to ASTRA →";
          link.style.display = "inline-block";
          link.style.marginTop = "16px";
          result.appendChild(document.createElement("br"));
          result.appendChild(link);
        }
      } catch {
        result.textContent = "Verification is temporarily unavailable. Please try again.";
      } finally {
        verifyButton.disabled = false;
      }
    });
  }

  if (resetForm && resetTokenInput) {
    if (fragmentToken) resetTokenInput.value = fragmentToken;
    resetForm.addEventListener("submit", async event => {
      event.preventDefault();
      const button = resetForm.querySelector("button[type=submit]");
      button.disabled = true;
      try {
        const response = await fetch("/auth/password-reset/confirm", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            token: resetTokenInput.value,
            new_password: document.getElementById("new-password").value
          })
        });
        result.textContent = response.ok
          ? "Password updated. You can now sign in."
          : "This link is invalid or expired, or the password did not meet the requirements.";
      } catch {
        result.textContent = "Password reset is temporarily unavailable. Please try again.";
      } finally {
        button.disabled = false;
      }
    });
  }
})();
