/**
 * 流媒体与出口 IP 检测脚本（兼容 Clash.app [Hako] / Surge / Shadowrocket）
 * 按需检测当前路由出口 IP 与 Netflix、YouTube、Disney+ 解锁状态。
 */
(function () {
  "use strict";

  var UA =
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15";
  var REQ_TIMEOUT_SEC = 8;
  var JS_TIMEOUT_MS = 9000;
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

  function httpRequest(method, url, extraHeaders, extraOpts) {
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
      if (extraOpts) {
        Object.keys(extraOpts).forEach(function (k) {
          opts[k] = extraOpts[k];
        });
      }

      var timer = setTimeout(function () {
        if (settled) return;
        settled = true;
        resolve({ ok: false, timedOut: true, status: 0, headers: {}, body: "" });
      }, JS_TIMEOUT_MS);

      var fn = method === "HEAD" ? $httpClient.head : $httpClient.get;
      fn(opts, function (err, resp, data) {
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

  function getHeader(headers, targetKey) {
    if (!headers || typeof headers !== "object") return "";
    var target = targetKey.toLowerCase();
    var keys = Object.keys(headers);
    for (var i = 0; i < keys.length; i += 1) {
      if (keys[i].toLowerCase() === target) {
        var val = headers[keys[i]];
        return Array.isArray(val) ? String(val[0] || "") : String(val || "");
      }
    }
    return "";
  }

  function compactText(text, maxLen) {
    var clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "";
    return clean.length > maxLen ? clean.slice(0, maxLen - 3) + "..." : clean;
  }

  function evalExit(geoRes) {
    if (!geoRes.ok) {
      return geoRes.timedOut ? "查询超时" : "未获取";
    }
    try {
      var data = JSON.parse(geoRes.body || "{}");
      var ip = data.ip || "";
      var cc = (data.country_code || "").toUpperCase();
      var isp = compactText(data.isp || data.organization || "", 24);
      if (!ip) return "解析失败";
      var meta = [cc, isp].filter(Boolean).join(" · ");
      return meta ? ip + " (" + meta + ")" : ip;
    } catch (e) {
      return "解析失败";
    }
  }

  function checkNetflix() {
    return httpRequest("GET", "https://www.netflix.com/title/81280792").then(
      function (res) {
        if (!res.ok) {
          return { state: "err", text: res.timedOut ? "检测超时" : "请求异常" };
        }
        if (res.status === 200) {
          var origUrl = getHeader(res.headers, "x-originating-url");
          var match = origUrl.match(/\/([a-z]{2}(?:-[a-z]{2})?)\/title\//i);
          var region = match ? match[1].toUpperCase() : "";
          return {
            state: "full",
            text: region ? "全解锁 (" + region + ")" : "全解锁",
          };
        }
        if (res.status === 404 || res.status === 403) {
          return httpRequest("GET", "https://www.netflix.com/title/80018499").then(
            function (resOrig) {
              if (!resOrig.ok) {
                return {
                  state: "err",
                  text: resOrig.timedOut ? "检测超时" : "请求异常",
                };
              }
              if (resOrig.status === 200) {
                return { state: "partial", text: "仅自制剧" };
              }
              return {
                state: "blocked",
                text: "未解锁 (HTTP " + resOrig.status + ")",
              };
            }
          );
        }
        return { state: "blocked", text: "未解锁 (HTTP " + res.status + ")" };
      }
    );
  }

  function evalYouTube(ytRes) {
    if (!ytRes.ok) {
      return {
        state: "err",
        text: ytRes.timedOut ? "检测超时" : "请求异常",
      };
    }
    var body = ytRes.body || "";
    var glMatch = body.match(/"INNERTUBE_CONTEXT_GL"\s*:\s*"([A-Z]{2})"/);
    var gl = glMatch ? glMatch[1] : "";
    if (body.toLowerCase().indexOf("not available in your country") !== -1) {
      return { state: "blocked", text: "未解锁" + (gl ? " (" + gl + ")" : "") };
    }
    if (ytRes.status === 200) {
      return { state: "full", text: "支持" + (gl ? " (" + gl + ")" : "") };
    }
    return { state: "err", text: "异常 (HTTP " + ytRes.status + ")" };
  }

  function evalDisney(dpRes) {
    if (!dpRes.ok) {
      return {
        state: "err",
        text: dpRes.timedOut ? "检测超时" : "请求异常",
      };
    }
    var loc = getHeader(dpRes.headers, "location").toLowerCase();
    if (dpRes.status === 403 || (loc && loc.indexOf("unavailable") !== -1)) {
      return { state: "blocked", text: "未解锁" };
    }
    if (
      dpRes.status === 200 ||
      dpRes.status === 301 ||
      dpRes.status === 302 ||
      dpRes.status === 307 ||
      dpRes.status === 308
    ) {
      var region =
        getHeader(dpRes.headers, "physical-location") ||
        getHeader(dpRes.headers, "region");
      return {
        state: "full",
        text: region ? "支持 (" + region.toUpperCase() + ")" : "支持",
      };
    }
    return { state: "err", text: "异常 (HTTP " + dpRes.status + ")" };
  }

  Promise.all([
    httpRequest("GET", "https://api.ip.sb/geoip"),
    checkNetflix(),
    httpRequest(
      "GET",
      "https://www.youtube.com/premium",
      { "Accept-Language": "en-US,en;q=0.9" }
    ),
    httpRequest("HEAD", "https://www.disneyplus.com/", null, {
      "auto-redirect": false,
    }),
  ])
    .then(function (results) {
      var exitLine = evalExit(results[0]);
      var nf = results[1];
      var yt = evalYouTube(results[2]);
      var dp = evalDisney(results[3]);

      var states = [nf.state, yt.state, dp.state];
      var fullCount = states.filter(function (s) {
        return s === "full";
      }).length;
      var anyAvail = states.some(function (s) {
        return s === "full" || s === "partial";
      });
      var color = fullCount === 3 ? "#007AFF" : anyAvail ? "#FF9500" : "#FF3B30";

      var lines = [
        "出口: " + exitLine,
        "Netflix: " + nf.text,
        "YouTube: " + yt.text,
        "Disney+: " + dp.text,
      ];

      finish({
        title: "流媒体与出口检测",
        content: lines.join("\n"),
        icon: "play.tv",
        "icon-color": color,
      });
    })
    .catch(function (err) {
      finish({
        title: "流媒体与出口检测",
        content: "检测脚本异常: " + String(err),
        icon: "play.tv",
        "icon-color": "#FF3B30",
      });
    });
})();
