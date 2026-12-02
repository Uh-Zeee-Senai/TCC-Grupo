(() => {
  if (location.hostname !== '127.0.0.1' || window.pywebview) return;
  const key = 'orbit.window.' + location.pathname;
  const grant = new URLSearchParams(location.hash.slice(1)).get('orbit');
  if (grant) {
    history.replaceState(null, '', location.pathname + location.search);
    sessionStorage.setItem(key, grant);
  }
  const token = grant || sessionStorage.getItem(key);
  if (!token) return;
  window.orbitBrowser = true;
  window.pywebview = { api: new Proxy({}, { get(_, method) {
    return async (...args) => {
      const response = await fetch('/_orbit/rpc', { method:'POST', credentials:'omit',
        headers:{'Content-Type':'application/json', Authorization:'Bearer ' + token},
        body:JSON.stringify({method,args}) });
      return response.json();
    };
  } }) };
})();
