import streamlit as st

from utils.db import get_client

ROLE_LABELS = {"admin": "관리자", "teacher": "교사", "pending": "승인 대기", "unassigned": "미배정"}

LOGIN_HTML = """
<div class="kakao-login">
  <p role="status"></p>
  <a class="kakao" rel="opener" hidden>카카오로 로그인</a>
  <button type="button" class="logout" hidden>로그아웃</button>
</div>
"""

LOGIN_CSS = """
.kakao-login {font-family: 'Noto Sans KR', sans-serif;}
.kakao-login p {margin: 0 0 .4rem; font-size: .85rem; color: #3b5f85;}
.kakao-login p:empty {display: none;}
.kakao-login button, .kakao-login a {display: block; box-sizing: border-box; width: 100%; text-align: center; text-decoration: none;
  border-radius: 999px; font-weight: 700; cursor: pointer; font-family: inherit;}
.kakao-login [hidden] {display: none;}
.kakao-login .kakao {background: #FEE500; color: rgba(0, 0, 0, .85); border: 0; padding: .6rem 1rem; font-size: .95rem;}
.kakao-login .logout {background: #fff; color: #1b3a5c; border: 2px solid #8ec9f5; padding: .4rem 1rem; font-size: .85rem;}
.kakao-login button:disabled {opacity: .6; cursor: default;}
"""

LOGIN_JS = """
let sentToken = null;
let push = null;
let boot = null;
let authorize = null;

const send = (token) => {
  if (push && token !== sentToken) {
    sentToken = token;
    push("token", token);
  }
};

async function start(data) {
  let page = location;
  try {
    void window.top.location.origin;
    page = window.top.location;
  } catch {}
  const { createClient } = await import("https://esm.sh/@supabase/supabase-js@2.89.0?bundle");
  const client = createClient(data.url, data.key, {
    auth: { flowType: "pkce", detectSessionInUrl: false, storage: localStorage,
            storageKey: "kinder-kakao-login", autoRefreshToken: true }
  });
  const urls = [new URL(page.href), new URL(location.href)];
  const code = urls.map(u => u.searchParams.get("code")).find(Boolean);
  let failed = urls.some(u => u.searchParams.has("error"));
  for (const w of new Set([window, window.top])) {
    try {
      if (w.location.search) w.history.replaceState(w.history.state, "", w.location.pathname);
    } catch {}
  }
  if (code) {
    const { error } = await client.auth.exchangeCodeForSession(code);
    failed ||= Boolean(error);
  }
  client.auth.onAuthStateChange((_event, next) => send(next?.access_token ?? null));
  return { client, page, failed };
}

export default async function ({ data, parentElement, setStateValue }) {
  push = setStateValue;
  const status = parentElement.querySelector("p");
  const login = parentElement.querySelector(".kakao");
  const logout = parentElement.querySelector(".logout");
  try {
    boot ??= start(data);
    const { client, page, failed } = await boot;
    const { data: user, error } = await client.auth.getUser();
    const { data: session } = await client.auth.getSession();
    if (!error && user.user && session.session) {
      logout.hidden = false;
      logout.onclick = async () => {
        logout.disabled = true;
        await client.auth.signOut({ scope: "local" });
        authorize = null;
        send(null);
        logout.hidden = true;
        login.hidden = false;
        logout.disabled = false;
      };
      send(session.session.access_token);
      return;
    }
    status.textContent = failed ? "로그인을 완료하지 못했습니다. 다시 시도해 주세요." : "선생님은 카카오로 로그인해 주세요.";
    send(null);
    authorize ??= client.auth.signInWithOAuth({
      provider: "kakao", options: { redirectTo: page.origin + "/", skipBrowserRedirect: true }
    }).then(({ data: started, error }) => {
      if (error) throw error;
      const url = new URL(started.url);
      const scopes = (url.searchParams.get("scope") || "").split(" ").filter(s => s && s !== "account_email");
      url.searchParams.set("scope", scopes.join(" "));
      return url.href;
    });
    login.href = await authorize;
    login.target = window.top === window ? "_self" : "_blank";
    login.hidden = false;
  } catch {
    boot = null;
    authorize = null;
    status.textContent = "로그인 화면을 불러오지 못했습니다. 새로고침해 주세요.";
  }
}
"""

_component = st.components.v2.component("kakao_login", html=LOGIN_HTML, css=LOGIN_CSS, js=LOGIN_JS)


def kakao_login():
    config = st.secrets["supabase"]
    token = _component(key="kakao_login", data={"url": config["url"], "key": config["publishable_key"]},
                       default={"token": None}, on_token_change=lambda: None).token
    if not token:
        st.session_state.pop("login", None)
        return None
    cached = st.session_state.get("login")
    if cached and cached["token"] == token and cached.get("role") not in ("pending", "unassigned"):
        return cached
    try:
        user = get_client().auth.get_user(token).user
        staff = get_client().table("staff").select("role").eq("user_id", user.id).execute().data
    except Exception:
        st.caption("로그인을 확인하지 못했습니다. 새로고침 후 다시 로그인해 주세요.")
        return None
    meta = user.user_metadata or {}
    login = {"token": token, "user_id": user.id,
             "name": meta.get("full_name") or meta.get("name") or meta.get("nickname") or "선생님",
             "role": staff[0]["role"] if staff else "pending", "classes": []}
    if login["role"] == "teacher":
        try:
            login["classes"] = (get_client().table("class_assignments")
                                .select("part, grade, class_no, position").eq("user_id", user.id).execute().data)
        except Exception:
            st.caption("담당 반을 불러오지 못했습니다. 새로고침해 주세요.")
    st.session_state["login"] = login
    return login
