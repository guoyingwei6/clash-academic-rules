/**
 * AI 解锁检测脚本（兼容 Clash.app [Hako] / Surge / Shadowrocket）
 * 按需检测 ChatGPT / Claude / Gemini 在当前路由出口下的解锁状态与地区代码。
 */
(function () {
  "use strict";

  var UA =
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15";
  var REQ_TIMEOUT_SEC = 8;
  var JS_TIMEOUT_MS = 9000;
  var BLOCKED_CC2 = {
    CN: 1,
    HK: 1,
    MO: 1,
    RU: 1,
    BY: 1,
    IR: 1,
    KP: 1,
    SY: 1,
    CU: 1,
    VE: 1,
  };
  var BLOCKED_CC3 = {
    CHN: 1,
    HKG: 1,
    MAC: 1,
    RUS: 1,
    BLR: 1,
    IRN: 1,
    PRK: 1,
    SYR: 1,
    CUB: 1,
    VEN: 1,
  };

  var finished = false;
  var nodeName =
    typeof $environment === "object" &&
    $environment &&
    $environment.params &&
    typeof $environment.params.node === "string" &&
    $environment.params.node
      ? $environment.params.node
      : "";

  function finish(payload) {
    if (finished) return;
    finished = true;
    $done(payload);
  }

  function httpGet(url, extraHeaders) {
    return new Promise(function (resolve) {
      var settled = false;
      var headers = {
        "User-Agent": UA,
      };
      if (extraHeaders) {
        Object.keys(extraHeaders).forEach(function (k) {
          headers[k] = extraHeaders[k];
        });
      }
      var opts = {
        url: url,
        headers: headers,
        timeout: REQ_TIMEOUT_SEC,
      };
      if (nodeName) {
        opts.node = nodeName;
      }

      var timer = setTimeout(function () {
        if (settled) return;
        settled = true;
        resolve({ ok: false, timedOut: true, status: 0, headers: {}, body: "" });
      }, JS_TIMEOUT_MS);

      $httpClient.get(opts, function (err, resp, data) {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        if (err) {
          resolve({
            ok: false,
            timedOut: String(err).toLowerCase().indexOf("timeout") !== -1,
            error: String(err),
            status: 0,
            headers: {},
            body: "",
          });
          return;
        }
        var status = resp && (resp.status || resp.statusCode || 0);
        resolve({
          ok: true,
          timedOut: false,
          status: status,
          headers: (resp && resp.headers) || {},
          body: typeof data === "string" ? data : "",
        });
      });
    });
  }

  function parseTrace(body) {
    var out = {};
    if (!body) return out;
    body.split(/\r?\n/).forEach(function (line) {
      var idx = line.indexOf("=");
      if (idx > 0) {
        out[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
      }
    });
    return out;
  }

  function evalChatGPT(traceRes, apiRes) {
    var trace = traceRes.ok ? parseTrace(traceRes.body) : {};
    var loc = (trace.loc || "").toUpperCase();
    var warp = (trace.warp || "").toLowerCase();
    var body = apiRes.body || "";

    if (
      apiRes.ok &&
      (apiRes.status === 403 || body.indexOf("unsupported_country") !== -1)
    ) {
      return {
        state: "blocked",
        text: "受限" + (loc ? " (" + loc + ")" : ""),
        ip: trace.ip || "",
        loc: loc,
      };
    }

    if (
      apiRes.ok &&
      apiRes.status === 401 &&
      body.indexOf("invalid_request_error") !== -1
    ) {
      if (loc && BLOCKED_CC2[loc]) {
        return { state: "blocked", text: "受限 (" + loc + ")", ip: trace.ip || "", loc: loc };
      }
      var suffix = loc ? " (" + loc + (warp === "on" || warp === "plus" ? "·WARP" : "") + ")" : "";
      return { state: "ok", text: "支持" + suffix, ip: trace.ip || "", loc: loc };
    }

    if (traceRes.ok && loc) {
      if (BLOCKED_CC2[loc]) {
        return { state: "blocked", text: "受限 (" + loc + ")", ip: trace.ip || "", loc: loc };
      }
      return {
        state: "err",
        text: apiRes.timedOut ? "API 超时 (" + loc + ")" : "API 异常 (" + loc + ")",
        ip: trace.ip || "",
        loc: loc,
      };
    }

    return {
      state: "err",
      text: traceRes.timedOut || apiRes.timedOut ? "检测超时" : "请求异常",
      ip: "",
      loc: "",
    };
  }

  function evalClaude(traceRes) {
    if (!traceRes.ok) {
      return {
        state: "err",
        text: traceRes.timedOut ? "检测超时" : "请求异常",
      };
    }
    var trace = parseTrace(traceRes.body);
    var loc = (trace.loc || "").toUpperCase();
    if (!loc) {
      return { state: "err", text: "响应异常 (HTTP " + traceRes.status + ")" };
    }
    if (BLOCKED_CC2[loc]) {
      return { state: "blocked", text: "受限 (" + loc + ")" };
    }
    return { state: "ok", text: "支持 (" + loc + ")" };
  }

  function evalGemini(gemRes) {
    if (!gemRes.ok) {
      return {
        state: "err",
        text: gemRes.timedOut ? "检测超时" : "请求异常",
      };
    }
    var body = gemRes.body || "";
    var lower = body.toLowerCase();
    var m = body.match(/,2,1,200,"([A-Z]{3})"/);
    var cc = m ? m[1] : "";

    if (
      lower.indexOf("isn't supported in your country") !== -1 ||
      lower.indexOf("not available in your country") !== -1 ||
      (cc && BLOCKED_CC3[cc])
    ) {
      return { state: "blocked", text: "受限" + (cc ? " (" + cc + ")" : "") };
    }
    if (gemRes.status === 200) {
      if (cc) {
        return { state: "ok", text: "支持 (" + cc + ")" };
      }
      return { state: "ok", text: "可访问" };
    }
    if (gemRes.status === 403 || gemRes.status === 400) {
      return { state: "blocked", text: "受限 (HTTP " + gemRes.status + ")" };
    }
    return { state: "err", text: "异常 (HTTP " + gemRes.status + ")" };
  }

  Promise.all([
    httpGet("https://chatgpt.com/cdn-cgi/trace"),
    httpGet("https://api.openai.com/v1/models"),
    httpGet("https://claude.ai/cdn-cgi/trace"),
    httpGet("https://gemini.google.com/app", { "Accept-Language": "en-US,en;q=0.9" }),
  ])
    .then(function (results) {
      var gpt = evalChatGPT(results[0], results[1]);
      var claude = evalClaude(results[2]);
      var gemini = evalGemini(results[3]);

      var exitText =
        gpt.ip && gpt.loc
          ? gpt.ip + " (" + gpt.loc + ")"
          : gpt.ip || gpt.loc || "未获取";

      var states = [gpt.state, claude.state, gemini.state];
      var okCount = states.filter(function (s) {
        return s === "ok";
      }).length;
      var color = okCount === 3 ? "#10A37F" : okCount > 0 ? "#FF9500" : "#FF3B30";

      var lines = [
        "AI 出口: " + exitText,
        "ChatGPT: " + gpt.text,
        "Claude: " + claude.text,
        "Gemini: " + gemini.text,
      ];

      finish({
        title: "AI 解锁检测",
        content: lines.join("\n"),
        icon: "sparkles",
        "icon-color": color,
      });
    })
    .catch(function (err) {
      finish({
        title: "AI 解锁检测",
        content: "检测脚本异常: " + String(err),
        icon: "sparkles",
        "icon-color": "#FF3B30",
      });
    });
})();
