/* PATREOAIX screen lock helpers: Face ID / fingerprint (WebAuthn) in the browser.
   Used by the lock screen (store/app_lock.html) and Profile → Security. */
(function () {
    const b2u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    const u2b = s => { s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; return Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer; };
    const csrf = () => (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || '';
    const post = (url, body) => fetch(url, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify(body || {}) }).then(r => r.json());

    async function supported() {
        try {
            return !!(window.PublicKeyCredential && PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable
                      && await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable());
        } catch (e) { return false; }
    }

    async function register(name) {
        const o = await post('/lock/passkey/register/options/');
        o.challenge = u2b(o.challenge);
        o.user.id = u2b(o.user.id);
        (o.excludeCredentials || []).forEach(c => { c.id = u2b(c.id); });
        const cred = await navigator.credentials.create({ publicKey: o });
        const r = cred.response;
        return post('/lock/passkey/register/verify/', { name, credential: {
            id: cred.id, rawId: b2u(cred.rawId), type: cred.type,
            response: { clientDataJSON: b2u(r.clientDataJSON), attestationObject: b2u(r.attestationObject),
                        transports: r.getTransports ? r.getTransports() : [] },
            clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {} } });
    }

    async function unlock(next) {
        const o = await post('/lock/passkey/auth/options/');
        o.challenge = u2b(o.challenge);
        (o.allowCredentials || []).forEach(c => { c.id = u2b(c.id); });
        const cred = await navigator.credentials.get({ publicKey: o });
        const r = cred.response;
        return post('/lock/passkey/auth/verify/', { next, credential: {
            id: cred.id, rawId: b2u(cred.rawId), type: cred.type,
            response: { clientDataJSON: b2u(r.clientDataJSON), authenticatorData: b2u(r.authenticatorData),
                        signature: b2u(r.signature), userHandle: r.userHandle ? b2u(r.userHandle) : null },
            clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {} } });
    }

    window.PXLock = { supported, register, unlock, post };
})();
