#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# RK3568 开发板网页文件管理器：目录浏览 / 上传（含目录）/ 下载（文件与目录zip）/ 删除
# 依赖：仅 Python 3 标准库（http.server + cgi + zipfile）

import os
import re
import sys
import json
import html
import shutil
import tempfile
import zipfile
import datetime
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ===== 配置 =====
ROOT = "/userdata/www"          # 文件根目录（与 nginx 网页目录共用）
HOST = "0.0.0.0"
PORT = 80
MAX_NAME_LEN = 200              # 单个文件名长度上限

# ===== 页面模板 =====
PAGE_HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f5f5f7">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#000000">
<title>文件管理器 · RK3568</title>
<style>
  /* ===== 设计变量：浅色 / 深色（对齐 guotao-sun/408 站点风格） ===== */
  :root{
    --bg:#f5f5f7; --surface:#ffffff; --surface-2:#f5f5f7;
    --text:#1d1d1f; --text-2:#6e6e73; --text-3:#86868b;
    --accent:#0071e3; --accent-soft:rgba(0,113,227,.1);
    --ok:#248a3d; --ok-soft:rgba(52,199,89,.12); --ok-edge:rgba(52,199,89,.35);
    --danger:#d70015; --danger-soft:rgba(255,59,48,.1); --danger-edge:rgba(255,59,48,.35);
    --border:rgba(0,0,0,.08); --border-strong:rgba(0,0,0,.16);
    --nav-bg:rgba(255,255,255,.65);
    --glass:rgba(255,255,255,.6); --glass-edge:rgba(255,255,255,.6);
    --wash-a:rgba(0,113,227,.16); --wash-b:rgba(94,92,230,.14);
    --shadow-sm:0 1px 2px rgba(0,0,0,.04),0 2px 8px rgba(0,0,0,.04);
    --shadow-md:0 2px 6px rgba(0,0,0,.05),0 12px 28px rgba(0,0,0,.08);
    --shadow-lg:0 4px 12px rgba(0,0,0,.06),0 24px 48px rgba(0,0,0,.12);
    --ease:cubic-bezier(.32,.72,0,1);
  }
  @media (prefers-color-scheme: dark){
    :root{
      --bg:#000000; --surface:#1c1c1e; --surface-2:#2c2c2e;
      --text:#f5f5f7; --text-2:#a1a1a6; --text-3:#86868b;
      --accent:#2997ff; --accent-soft:rgba(41,151,255,.16);
      --ok:#30d158; --ok-soft:rgba(48,209,88,.14); --ok-edge:rgba(48,209,88,.4);
      --danger:#ff453a; --danger-soft:rgba(255,69,58,.14); --danger-edge:rgba(255,69,58,.4);
      --border:rgba(255,255,255,.1); --border-strong:rgba(255,255,255,.22);
      --nav-bg:rgba(22,22,23,.65);
      --glass:rgba(28,28,30,.55); --glass-edge:rgba(255,255,255,.12);
      --wash-a:rgba(41,151,255,.22); --wash-b:rgba(191,90,242,.18);
      --shadow-sm:0 1px 2px rgba(0,0,0,.3),0 2px 8px rgba(0,0,0,.3);
      --shadow-md:0 2px 6px rgba(0,0,0,.35),0 12px 28px rgba(0,0,0,.45);
      --shadow-lg:0 4px 12px rgba(0,0,0,.4),0 24px 48px rgba(0,0,0,.55);
    }
  }
  /* ===== 手动背景主题：html[data-theme] 覆盖默认（含系统深色），选择器优先级更高 ===== */
  html[data-theme="white"]{
    --bg:#ffffff; --surface:#ffffff; --surface-2:#f5f5f7;
    --text:#1d1d1f; --text-2:#6e6e73; --text-3:#86868b;
    --accent:#0071e3; --accent-soft:rgba(0,113,227,.1);
    --ok:#248a3d; --ok-soft:rgba(52,199,89,.12); --ok-edge:rgba(52,199,89,.35);
    --danger:#d70015; --danger-soft:rgba(255,59,48,.1); --danger-edge:rgba(255,59,48,.35);
    --border:rgba(0,0,0,.1); --border-strong:rgba(0,0,0,.18);
    --nav-bg:rgba(255,255,255,.65);
    --glass:rgba(255,255,255,.6); --glass-edge:rgba(255,255,255,.6);
    --wash-a:rgba(0,113,227,.16); --wash-b:rgba(94,92,230,.14);
    --shadow-sm:0 1px 2px rgba(0,0,0,.04),0 2px 8px rgba(0,0,0,.04);
    --shadow-md:0 2px 6px rgba(0,0,0,.05),0 12px 28px rgba(0,0,0,.08);
    --shadow-lg:0 4px 12px rgba(0,0,0,.06),0 24px 48px rgba(0,0,0,.12);
  }
  html[data-theme="black"]{
    --bg:#393436; --surface:#403b3d; --surface-2:#4b4748;
    --text:#c6c2c1; --text-2:#a9a5a4; --text-3:#8b8786;
    --accent:#4cc38a; --accent-soft:rgba(76,195,138,.16);
    --ok:#30d158; --ok-soft:rgba(48,209,88,.16); --ok-edge:rgba(48,209,88,.4);
    --danger:#ff6961; --danger-soft:rgba(255,105,97,.16); --danger-edge:rgba(255,105,97,.4);
    --border:rgba(255,255,255,.12); --border-strong:rgba(255,255,255,.24);
    --nav-bg:rgba(75,71,72,.6);
    --glass:rgba(64,59,61,.6); --glass-edge:rgba(255,255,255,.1);
    --wash-a:rgba(76,195,138,.26); --wash-b:rgba(140,120,160,.28);
    --shadow-sm:0 1px 2px rgba(0,0,0,.3),0 2px 8px rgba(0,0,0,.3);
    --shadow-md:0 2px 6px rgba(0,0,0,.35),0 12px 28px rgba(0,0,0,.45);
    --shadow-lg:0 4px 12px rgba(0,0,0,.4),0 24px 48px rgba(0,0,0,.55);
  }
  html[data-theme="green"]{
    --bg:#c7edcc; --surface:#eaf7ec; --surface-2:#d8efdb;
    --text:#1f2a22; --text-2:#5f7a66; --text-3:#5f7a66;
    --accent:#1f6f5c; --accent-soft:rgba(31,111,92,.12);
    --ok:#1f7a4d; --ok-soft:rgba(31,122,77,.12); --ok-edge:rgba(31,122,77,.35);
    --danger:#b4372e; --danger-soft:rgba(180,55,46,.1); --danger-edge:rgba(180,55,46,.35);
    --border:#a8d4ae; --border-strong:#7fbf8a;
    --nav-bg:rgba(234,247,236,.65);
    --glass:rgba(234,247,236,.6); --glass-edge:rgba(255,255,255,.6);
    --wash-a:rgba(31,111,92,.22); --wash-b:rgba(255,255,255,.5);
    --shadow-sm:0 1px 2px rgba(31,42,34,.05),0 2px 8px rgba(31,42,34,.05);
    --shadow-md:0 2px 6px rgba(31,42,34,.06),0 12px 28px rgba(31,42,34,.09);
    --shadow-lg:0 4px 12px rgba(31,42,34,.07),0 24px 48px rgba(31,42,34,.13);
  }
  html[data-theme="yellow"]{
    --bg:#faf3d9; --surface:#fffbe9; --surface-2:#f1e8c8;
    --text:#2b2718; --text-2:#8a8158; --text-3:#8a8158;
    --accent:#1f6f5c; --accent-soft:rgba(31,111,92,.12);
    --ok:#1f7a4d; --ok-soft:rgba(31,122,77,.12); --ok-edge:rgba(31,122,77,.35);
    --danger:#b4372e; --danger-soft:rgba(180,55,46,.1); --danger-edge:rgba(180,55,46,.35);
    --border:#e0d5ac; --border-strong:#c9bc85;
    --nav-bg:rgba(255,251,233,.65);
    --glass:rgba(255,251,233,.6); --glass-edge:rgba(255,255,255,.6);
    --wash-a:rgba(214,178,66,.26); --wash-b:rgba(255,255,255,.5);
    --shadow-sm:0 1px 2px rgba(43,39,24,.05),0 2px 8px rgba(43,39,24,.05);
    --shadow-md:0 2px 6px rgba(43,39,24,.06),0 12px 28px rgba(43,39,24,.09);
    --shadow-lg:0 4px 12px rgba(43,39,24,.07),0 24px 48px rgba(43,39,24,.13);
  }
  html[data-theme="gray"]{
    --bg:#e8e8ed; --surface:#f7f7fa; --surface-2:#dcdce2;
    --text:#1d1d1f; --text-2:#6e6e73; --text-3:#86868b;
    --accent:#0071e3; --accent-soft:rgba(0,113,227,.1);
    --ok:#248a3d; --ok-soft:rgba(52,199,89,.12); --ok-edge:rgba(52,199,89,.35);
    --danger:#d70015; --danger-soft:rgba(255,59,48,.1); --danger-edge:rgba(255,59,48,.35);
    --border:#c7c7cc; --border-strong:#a1a1a6;
    --nav-bg:rgba(247,247,250,.65);
    --glass:rgba(247,247,250,.6); --glass-edge:rgba(255,255,255,.6);
    --wash-a:rgba(0,113,227,.14); --wash-b:rgba(94,92,230,.12);
    --shadow-sm:0 1px 2px rgba(0,0,0,.05),0 2px 8px rgba(0,0,0,.05);
    --shadow-md:0 2px 6px rgba(0,0,0,.06),0 12px 28px rgba(0,0,0,.09);
    --shadow-lg:0 4px 12px rgba(0,0,0,.07),0 24px 48px rgba(0,0,0,.13);
  }
  /* ===== 背景切换按钮与面板 ===== */
  .nav-right{ display:flex; align-items:center; gap:.75rem; }
  .themebtn{
    display:inline-flex; align-items:center; gap:.4rem; padding:.35rem .8rem;
    border:1px solid var(--border-strong); border-radius:999px; background:var(--surface);
    color:var(--text); font-size:.82rem; font-weight:550; cursor:pointer;
    transition:border-color .2s, background .2s, transform .1s ease-out;
  }
  .themebtn:hover{ border-color:var(--accent); }
  .themebtn:active{ transform:scale(.97); }
  .tdot{ width:12px; height:12px; border-radius:50%; border:1px solid var(--border-strong);
         background:var(--bg); }
  .themepanel{
    display:none; position:fixed; right:16px; top:64px; z-index:60; width:196px;
    background:var(--surface); border:1px solid var(--border); border-radius:12px;
    box-shadow:var(--shadow-lg); padding:10px; transform-origin:top right;
  }
  .themepanel.open{ display:block; animation:tpop .16s ease-out; }
  @keyframes tpop{ from{ opacity:0; transform:scale(.96); } to{ opacity:1; transform:none; } }
  .tp-title{ display:block; font-size:11px; color:var(--text-3); letter-spacing:.5px; margin:0 0 6px 2px; }
  .tp-grid{ display:grid; grid-template-columns:1fr 1fr; gap:4px; }
  .swbtn{
    display:flex; align-items:center; gap:7px; width:100%;
    border:1px solid transparent; background:transparent; border-radius:8px;
    padding:6px 8px; font-size:13px; color:var(--text); cursor:pointer;
  }
  .swbtn:hover{ background:var(--accent-soft); border-color:var(--border); }
  .swbtn:active{ transform:scale(.97); }
  .swbtn.sel{ border-color:var(--accent); background:var(--accent-soft); font-weight:600; }
  .sw{ flex:0 0 auto; width:16px; height:16px; border-radius:50%; border:1px solid var(--border-strong); }
  @media (prefers-reduced-motion: reduce){
    .themepanel.open{ animation:none; }
    .swbtn:active, .themebtn:active{ transform:none; }
  }
  /* ===== 基础：系统字体、固定底色晕 ===== */
  *{ margin:0; padding:0; box-sizing:border-box; }
  html{ scroll-behavior:smooth; }
  body{
    background:var(--bg); color:var(--text); min-height:100vh;
    font:100%/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
    -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  }
  body::before{
    content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
    background:
      radial-gradient(52rem 32rem at 12% -6%, var(--wash-a), transparent 62%),
      radial-gradient(46rem 30rem at 96% 12%, var(--wash-b), transparent 60%),
      radial-gradient(60rem 36rem at 50% 108%, var(--wash-a), transparent 65%);
  }
  a{ color:inherit; text-decoration:none; }
  :focus-visible{ outline:2px solid var(--accent); outline-offset:2px; border-radius:8px; }
  .wrap{ max-width:60rem; margin:0 auto; padding:0 1.25rem; }
  /* ===== 吸顶半透明导航 ===== */
  .nav{
    position:sticky; top:0; z-index:50; background:var(--nav-bg);
    -webkit-backdrop-filter:blur(28px) saturate(180%);
    backdrop-filter:blur(28px) saturate(180%);
    border-bottom:1px solid var(--border);
    transition:box-shadow .3s var(--ease), background .3s var(--ease);
  }
  .nav.scrolled{ box-shadow:0 1px 0 rgba(0,0,0,.05),0 8px 24px rgba(0,0,0,.07); }
  .nav-in{ display:flex; align-items:center; justify-content:space-between; gap:1rem;
           padding:.7rem 1.25rem; max-width:60rem; margin:0 auto; }
  .brand{ display:inline-flex; align-items:center; gap:.5rem; font-weight:650;
          font-size:.95rem; letter-spacing:-.01em; }
  .brand svg{ color:var(--accent); }
  .nav-root{ font-size:.8rem; color:var(--text-3); }
  code{ background:var(--surface-2); border:1px solid var(--border); padding:.1rem .45rem;
        border-radius:6px; font-size:.78rem; color:var(--text-2); }
  /* ===== 入场动画：轻微上浮 ===== */
  @keyframes rise{ from{ opacity:0; transform:translateY(14px); } to{ opacity:1; transform:none; } }
  @keyframes fade{ from{ opacity:0; } to{ opacity:1; } }
  .rise{ animation:rise .55s var(--ease) both; }
  .d1{ animation-delay:.05s; } .d2{ animation-delay:.15s; } .d3{ animation-delay:.25s; }
  /* ===== 页首 ===== */
  .hero{ padding:2.5rem 0 1.5rem; }
  .badge{
    display:inline-flex; align-items:center; gap:.4rem;
    font-size:.78rem; font-weight:550; letter-spacing:.01em;
    color:var(--accent); background:var(--accent-soft);
    padding:.3rem .8rem; border-radius:999px;
  }
  h1{ margin:.8rem 0 0; font-size:clamp(1.9rem,5vw,2.6rem); line-height:1.08;
      letter-spacing:-.02em; font-weight:700; }
  .lead{ margin:.7rem 0 0; max-width:34rem; font-size:.95rem; line-height:1.6; color:var(--text-2); }
  /* ===== 卡片：磨玻璃材质 ===== */
  .card{
    background:var(--surface); border:1px solid var(--border); border-radius:1.25rem;
    padding:1.5rem; margin-bottom:1.25rem; box-shadow:var(--shadow-md);
    transition:box-shadow .3s var(--ease), border-color .3s; overflow-x:auto;
  }
  .card h2{ display:flex; align-items:center; gap:.5rem; font-size:1.05rem; font-weight:650;
            letter-spacing:-.015em; margin-bottom:1rem; }
  .card h2 svg{ color:var(--accent); flex-shrink:0; }
  .h2-sub{ font-size:.8rem; font-weight:400; color:var(--text-3); }
  .sec-head{ display:flex; align-items:center; justify-content:space-between; gap:1rem;
             flex-wrap:wrap; margin-bottom:1rem; }
  .sec-head h2{ margin-bottom:0; }
  .count{ font-size:.75rem; color:var(--accent); background:var(--accent-soft);
          padding:.2rem .65rem; border-radius:999px; font-weight:600; }
  .card,.msg,.themepanel{
    background-color:var(--glass);
    background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='140' height='140' filter='url(%23n)' opacity='0.045'/%3E%3C/svg%3E");
    -webkit-backdrop-filter:blur(24px) saturate(180%);
    backdrop-filter:blur(24px) saturate(180%);
    box-shadow:var(--shadow-sm), inset 0 1px 0 var(--glass-edge);
  }
  /* ===== 上传拖拽区 ===== */
  .drop{
    border:1.5px dashed var(--border-strong); border-radius:1rem; padding:1.6rem 1.25rem;
    text-align:center; color:var(--text-2); cursor:pointer; font-size:.9rem;
    transition:border-color .2s, color .2s, background .2s;
  }
  .drop:hover, .drop.drag{ border-color:var(--accent); color:var(--accent); background:var(--accent-soft); }
  .drop b{ font-weight:600; }
  .drop input[type=file]{ display:none; }
  #fileList{ margin-top:.8rem; font-size:.82rem; color:var(--text-2); text-align:left; word-break:break-all; }
  /* ===== 胶囊按钮 ===== */
  .btn{
    display:inline-flex; align-items:center; gap:.45rem; margin-top:1.1rem;
    padding:.7rem 1.5rem; border:none; border-radius:999px;
    background:var(--accent); color:#fff; font-size:.92rem; font-weight:600; cursor:pointer;
    box-shadow:var(--shadow-sm);
    transition:transform .25s var(--ease), box-shadow .25s var(--ease), background .2s;
  }
  .btn:hover{ transform:translateY(-1px); box-shadow:var(--shadow-md); }
  .btn:active{ transform:scale(.97); transition:transform .1s ease-out; }
  .btn:disabled{ background:var(--text-3); cursor:not-allowed; transform:none; box-shadow:none; }
  /* ===== 文件表格 ===== */
  table{ width:100%; border-collapse:collapse; font-size:.9rem; }
  th, td{ text-align:left; padding:.7rem .6rem; border-bottom:1px solid var(--border); }
  tr:last-child td{ border-bottom:none; }
  th{ color:var(--text-3); font-weight:600; font-size:.78rem; letter-spacing:.02em; }
  tr:hover td{ background:var(--accent-soft); }
  td a{ color:var(--accent); }
  .folder a{ display:inline-flex; align-items:center; gap:.45rem; color:var(--text); font-weight:600; }
  .folder a:hover{ color:var(--accent); }
  .folder svg{ color:var(--accent); flex-shrink:0; }
  .size, .time{ color:var(--text-2); font-variant-numeric:tabular-nums; }
  .time{ font-size:.82rem; }
  .empty{ text-align:center; color:var(--text-3); padding:1.4rem 0; }
  /* 操作链接：小胶囊 */
  .dl, .zip, .del{
    display:inline-flex; align-items:center; padding:.28rem .75rem; border-radius:999px;
    font-size:.8rem; font-weight:550; background:var(--accent-soft); color:var(--accent);
    transition:background .2s, transform .1s ease-out;
  }
  .dl:hover, .zip:hover{ background:var(--accent); color:#fff; }
  .dl:active, .zip:active, .del:active{ transform:scale(.95); }
  .del{ margin-left:.5rem; background:var(--danger-soft); color:var(--danger); }
  .del:hover{ background:var(--danger); color:#fff; }
  /* ===== 消息条 ===== */
  .msg{ padding:.8rem 1.1rem; border-radius:1rem; margin-bottom:1rem; font-size:.88rem;
        border:1px solid var(--border); }
  .msg.ok{ background:var(--ok-soft); color:var(--ok); border-color:var(--ok-edge); }
  .msg.err{ background:var(--danger-soft); color:var(--danger); border-color:var(--danger-edge); }
  /* ===== 面包屑 ===== */
  .crumb{ margin-bottom:1rem; font-size:.85rem; color:var(--text-3); }
  .crumb a{ color:var(--text-2); padding:.2rem .45rem; border-radius:8px; margin-right:.15rem;
            transition:color .2s, background .2s; }
  .crumb a:hover{ color:var(--text); background:var(--accent-soft); }
  .crumb .cur{ color:var(--text); font-weight:600; padding:.2rem .45rem; }
  /* ===== 进度条 ===== */
  .prog-wrap{ display:none; margin-bottom:1rem; }
  .prog-wrap.on{ display:block; }
  .progress{ height:8px; background:var(--surface-2); border:1px solid var(--border);
             border-radius:999px; overflow:hidden; }
  .progress .bar{ height:100%; width:0%; border-radius:999px;
                  background:linear-gradient(90deg,var(--accent),#5e5ce6); transition:width .15s; }
  .progress-label{ margin-top:.45rem; font-size:.8rem; color:var(--text-2);
                   font-variant-numeric:tabular-nums; }
  /* ===== 页脚 ===== */
  footer{ margin-top:2.5rem; border-top:1px solid var(--border);
          padding:1.5rem 0 2.25rem; font-size:.8rem; color:var(--text-3); }
  .foot-in{ display:flex; justify-content:space-between; gap:1rem; flex-wrap:wrap; }
  /* ===== 小屏适配 ===== */
  @media (max-width:640px){
    .nav-root{ display:none; }
    th, td{ padding:.6rem .4rem; }
    th:nth-child(3), td:nth-child(3){ display:none; }
    .card{ padding:1.1rem; }
  }
  /* ===== 无障碍：减弱动效 / 减弱透明 / 高对比 ===== */
  @media (prefers-reduced-motion: reduce){
    html{ scroll-behavior:auto; }
    .rise{ animation:fade .2s ease both; }
    .card,.btn,.dl,.zip,.del{ transition:opacity .2s ease; }
    .btn:hover{ transform:none; }
    .btn:active,.dl:active,.zip:active,.del:active{ transform:none; }
  }
  @media (prefers-reduced-transparency: reduce){
    .nav{ background:var(--bg); -webkit-backdrop-filter:none; backdrop-filter:none; }
    .card,.msg,.themepanel{ background:var(--surface); background-image:none;
               -webkit-backdrop-filter:none; backdrop-filter:none; box-shadow:var(--shadow-sm); }
    body::before{ display:none; }
  }
  @supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){
    .card,.msg,.themepanel{ background:var(--surface); background-image:none; box-shadow:var(--shadow-sm); }
    body::before{ display:none; }
  }
  @media (prefers-contrast: more){
    :root{ --border:rgba(0,0,0,.4); --border-strong:rgba(0,0,0,.6); --text-2:#3a3a3c; --text-3:#48484a; }
    .nav{ background:var(--bg); -webkit-backdrop-filter:none; backdrop-filter:none; }
    .card,.msg,.themepanel{ background:var(--surface); background-image:none;
               -webkit-backdrop-filter:none; backdrop-filter:none; box-shadow:var(--shadow-sm); border-width:1.5px; }
    body::before{ display:none; }
  }
  @media (prefers-contrast: more) and (prefers-color-scheme: dark){
    :root{ --border:rgba(255,255,255,.5); --border-strong:rgba(255,255,255,.7); --text-2:#d1d1d6; --text-3:#c7c7cc; }
  }
</style>
<script>
  // 首屏前应用已保存的背景，避免闪烁
  (function(){try{var t=localStorage.getItem('rk3568_fs_theme');if(t&&t!=='default')document.documentElement.setAttribute('data-theme',t);}catch(e){}})();
</script>
</head>
<body>
<header class="nav" id="nav">
  <div class="nav-in">
    <a class="brand" href="/">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>
      <span>文件管理器</span>
    </a>
    <div class="nav-right">
      <span class="nav-root">RK3568 · 根目录 <code>{ROOT}</code></span>
      <button id="themeBtn" class="themebtn" aria-haspopup="true" aria-expanded="false"><span class="tdot"></span><span>背景</span></button>
    </div>
  </div>
</header>
<!-- 主题面板挂在 body 下：避免嵌套在带 backdrop-filter 的吸顶条内导致 iOS 模糊失效 -->
<div class="themepanel" id="themePanel" role="menu" aria-label="背景颜色">
  <span class="tp-title">背景颜色 · 默认跟随系统</span>
  <div class="tp-grid">
    <button class="swbtn" data-theme="default" role="menuitemradio" aria-checked="false"><span class="sw" style="background:linear-gradient(135deg,#f5f5f7 50%,#1c1c1e 50%)"></span><span>默认</span></button>
    <button class="swbtn" data-theme="white" role="menuitemradio" aria-checked="false"><span class="sw" style="background:#ffffff"></span><span>白色</span></button>
    <button class="swbtn" data-theme="black" role="menuitemradio" aria-checked="false"><span class="sw" style="background:#393436"></span><span>黑色</span></button>
    <button class="swbtn" data-theme="green" role="menuitemradio" aria-checked="false"><span class="sw" style="background:#c7edcc"></span><span>浅绿</span></button>
    <button class="swbtn" data-theme="yellow" role="menuitemradio" aria-checked="false"><span class="sw" style="background:#faf3d9"></span><span>浅黄</span></button>
    <button class="swbtn" data-theme="gray" role="menuitemradio" aria-checked="false"><span class="sw" style="background:#e8e8ed"></span><span>灰色</span></button>
  </div>
</div>
<main class="wrap" id="top">
  <div class="hero rise d1">
    <span class="badge">RK3568 开发板</span>
    <h1>文件管理</h1>
    <p class="lead">支持文件与整个文件夹上传、单文件下载与目录打包下载，浅色 / 深色随系统切换。</p>
  </div>
  <div class="prog-wrap" id="progWrap">
    <div class="progress"><div class="bar" id="progBar"></div></div>
    <div class="progress-label" id="progLabel"></div>
  </div>
"""

PAGE_TAIL = """
</main>
<footer>
  <div class="wrap foot-in">
    <span>RK3568 · Python http.server · 端口 80</span>
    <span>界面风格对齐 guotao-sun/408</span>
  </div>
</footer>
<script>
  // 滚动边缘效果：内容滚过导航时加深分离
  (function(){
    var nav = document.getElementById('nav');
    var onScroll = function(){ nav.classList.toggle('scrolled', window.scrollY > 4); };
    window.addEventListener('scroll', onScroll, {passive:true});
    onScroll();
  })();
  // 背景切换：选择记忆在浏览器本地（localStorage），默认跟随系统深浅色
  (function(){
    var KEY = 'rk3568_fs_theme';
    var btn = document.getElementById('themeBtn');
    var panel = document.getElementById('themePanel');
    var sws = panel.querySelectorAll('.swbtn');
    function cur(){ try{ return localStorage.getItem(KEY) || 'default'; }catch(e){ return 'default'; } }
    function mark(t){
      for(var i=0;i<sws.length;i++){
        var on = sws[i].getAttribute('data-theme') === t;
        sws[i].classList.toggle('sel', on);
        sws[i].setAttribute('aria-checked', on ? 'true' : 'false');
      }
    }
    function apply(t){
      if(t === 'default') document.documentElement.removeAttribute('data-theme');
      else document.documentElement.setAttribute('data-theme', t);
      try{ localStorage.setItem(KEY, t); }catch(e){}
      mark(t);
    }
    function place(){
      var r = btn.getBoundingClientRect();
      panel.style.top = (r.bottom + 8) + 'px';
      panel.style.right = Math.max(8, window.innerWidth - r.right) + 'px';
    }
    function open(on){ panel.classList.toggle('open', on); btn.setAttribute('aria-expanded', on ? 'true' : 'false'); if(on) place(); }
    window.addEventListener('scroll', function(){ if(panel.classList.contains('open')) place(); }, {passive:true});
    window.addEventListener('resize', function(){ if(panel.classList.contains('open')) place(); });
    btn.addEventListener('click', function(e){ e.stopPropagation(); open(!panel.classList.contains('open')); });
    panel.addEventListener('click', function(e){
      e.stopPropagation();
      var b = e.target.closest('.swbtn');
      if(b) apply(b.getAttribute('data-theme'));
    });
    document.addEventListener('click', function(){ open(false); });
    document.addEventListener('keydown', function(e){ if(e.key === 'Escape') open(false); });
    mark(cur());
  })();
  var CURRENT_DIR = {CURRENT_DIR};
  var fileInput = document.getElementById('fileInput');
  var dirInput = document.getElementById('dirInput');
  var list = document.getElementById('fileList');
  var drop = document.getElementById('drop');
  var pendingFiles = [];   // 待上传列表：{file, path}
  var progWrap = document.getElementById('progWrap');
  var progBar = document.getElementById('progBar');
  var progLabel = document.getElementById('progLabel');

  function showProgress(pct, label){
    progWrap.className = 'prog-wrap on';
    progBar.style.width = pct + '%';
    progLabel.textContent = label;
  }
  function hideProgress(){ progWrap.className = 'prog-wrap'; }
  function fmtBytes(n){
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1048576).toFixed(1) + ' MB';
  }

  // 实时速度：每 1 秒采样一次（瞬时窗口速度）；传输不足 1 秒时用平均速度兜底
  var _spd = 0, _spdB = 0, _spdT = 0, _spdTimer = null;
  function resetSpeed(){
    _spd = 0; _spdB = 0; _spdT = 0;
    if (_spdTimer) { clearInterval(_spdTimer); _spdTimer = null; }
  }
  function startSpeed(getBytes, render){
    resetSpeed();
    _spdT = Date.now(); _spdB = getBytes();
    _spdTimer = setInterval(function(){
      var t = Date.now(), b = getBytes();
      var dt = (t - _spdT) / 1000;
      if (dt > 0.05) _spd = (b - _spdB) / dt;
      _spdB = b; _spdT = t;
      render();
    }, 1000);
    render();
  }
  function stopSpeed(){
    if (_spdTimer) { clearInterval(_spdTimer); _spdTimer = null; }
  }
  function finalizeSpeed(finalBytes){
    // 总时长不足 1 秒：用 总字节/总耗时 作为平均速度补上
    if (_spd <= 0 && _spdT) {
      var el = (Date.now() - _spdT) / 1000;
      if (el > 0) _spd = finalBytes / el;
    }
  }
  function speedText(){ return _spd > 0 ? fmtBytes(_spd) + '/s' : ''; }

  drop.addEventListener('click', function(e) {
    if (e.target === fileInput || e.target === dirInput) return;
    fileInput.click();
  });
  drop.addEventListener('dragover', function(e){ e.preventDefault(); drop.classList.add('drag'); });
  drop.addEventListener('dragleave', function(){ drop.classList.remove('drag'); });

  function setPending(arr){ pendingFiles = arr; showPending(); }

  function showPending(){
    list.innerHTML = '';
    for (var i = 0; i < pendingFiles.length; i++) {
      var div = document.createElement('div');
      div.textContent = (i+1) + '. ' + pendingFiles[i].path;
      list.appendChild(div);
    }
  }

  fileInput.addEventListener('change', function(){
    var arr = [];
    for (var i = 0; i < fileInput.files.length; i++) arr.push({file:fileInput.files[i], path:fileInput.files[i].name});
    setPending(arr);
  });
  dirInput.addEventListener('change', function(){
    var arr = [];
    for (var i = 0; i < dirInput.files.length; i++) arr.push({file:dirInput.files[i], path:dirInput.files[i].webkitRelativePath || dirInput.files[i].name});
    setPending(arr);
  });

  // 递归读取拖拽目录的内部文件（webkitGetAsEntry，Chrome/Edge 支持）
  function collectEntry(entry, base, out, cb){
    if (entry.isFile) {
      entry.file(function(f){
        out.push({file:f, path: base ? base + '/' + f.name : f.name});
        cb();
      }, cb);
    } else if (entry.isDirectory) {
      var reader = entry.createReader();
      var batch = [];
      (function readBatch(){
        reader.readEntries(function(entries){
          if (!entries.length) {
            var n = batch.length, done = 0;
            if (!n) { cb(); return; }
            batch.forEach(function(en){
              collectEntry(en, base ? base + '/' + entry.name : entry.name, out, function(){ if (++done === n) cb(); });
            });
          } else {
            batch = batch.concat(entries);
            readBatch();
          }
        }, cb);
      })();
    } else cb();
  }

  drop.addEventListener('drop', function(e){
    e.preventDefault(); drop.classList.remove('drag');
    var items = e.dataTransfer.items || [];
    var entries = [], i;
    for (i = 0; i < items.length; i++) {
      if (items[i].kind === 'file') {
        var en = items[i].webkitGetAsEntry ? items[i].webkitGetAsEntry() : null;
        if (en) entries.push(en);
      }
    }
    if (entries.length) {
      var out = [], n = entries.length, done = 0;
      entries.forEach(function(en){
        collectEntry(en, '', out, function(){ if (++done === n) setPending(out); });
      });
    } else {
      var arr = [];
      for (i = 0; i < e.dataTransfer.files.length; i++) arr.push({file:e.dataTransfer.files[i], path:e.dataTransfer.files[i].name});
      setPending(arr);
    }
  });

  function doUpload(){
    if (!pendingFiles.length) { alert('请先选择文件或文件夹'); return; }
    var fd = new FormData();
    pendingFiles.forEach(function(item){ fd.append('files', item.file, item.path); });
    var btn = document.getElementById('uploadBtn');
    btn.disabled = true; btn.textContent = '上传中...';
    var upLoaded = 0, upTotal = 0;
    function renderUp(){
      if (!upTotal) { showProgress(0, '正在上传 ... 0%（' + fmtBytes(upLoaded) + '，' + speedText() + '）'); return; }
      var pct = Math.round(upLoaded / upTotal * 100);
      showProgress(pct, '正在上传 ... ' + pct + '% （' + fmtBytes(upLoaded) + ' / ' + fmtBytes(upTotal) + '，' + speedText() + '）');
    }
    startSpeed(function(){ return upLoaded; }, renderUp);
    showProgress(0, '正在上传 ' + pendingFiles.length + ' 个文件 ...');
    var xhr = new XMLHttpRequest();
    xhr.open('POST', '/upload' + (CURRENT_DIR ? '?dir=' + encodeURIComponent(CURRENT_DIR) : ''), true);
    xhr.upload.onprogress = function(e){
      if (e.lengthComputable) { upLoaded = e.loaded; upTotal = e.total; }
    };
    xhr.onload = function(){
      if (xhr.status === 303 || xhr.status === 200) {
        progBar.style.width = '100%';
        progLabel.textContent = '✓ 上传完成，正在刷新列表 ...';
        setTimeout(function(){ location.href = '/'; }, 800);
      }
      else { stopSpeed(); hideProgress(); alert('上传失败（HTTP ' + xhr.status + '），请重试'); btn.disabled=false; btn.textContent='开始上传'; }
    };
    xhr.onerror = function(){ stopSpeed(); hideProgress(); alert('上传失败，请检查网络后重试'); btn.disabled=false; btn.textContent='开始上传'; };
    xhr.send(fd);
  }

  // 下载（文件/目录zip）：fetch 流式读取显示进度，完成后触发浏览器保存
  document.addEventListener('click', function(e) {
    var el = e.target;
    while (el && !(el.classList && el.classList.contains('dl'))) el = el.parentNode;
    if (!el) return;
    e.preventDefault();
    var href = el.getAttribute('href');
    var fname = el.getAttribute('data-file');
    var type = el.getAttribute('data-type') || 'file';
    var filename = fname || 'download';
    showProgress(0, '正在下载 ' + filename + ' ...');
    fetch(href).then(function(resp){
      if (!resp.ok) { hideProgress(); alert('下载失败（HTTP ' + resp.status + '）'); return null; }
      var total = +resp.headers.get('Content-Length') || 0;
      var received = 0;
      var chunks = [];
      var reader = resp.body.getReader();
      function renderDl(){
        if (total) {
          var pct = Math.round(received / total * 100);
          showProgress(pct, '正在下载 ' + filename + ' ... ' + pct + '% （' + fmtBytes(received) + ' / ' + fmtBytes(total) + '，' + speedText() + '）');
        } else {
          showProgress(0, '正在下载 ' + filename + ' ... ' + fmtBytes(received) + '，' + speedText());
        }
      }
      startSpeed(function(){ return received; }, renderDl);
      function pump(){
        return reader.read().then(function(r){
          if (r.done) {
            finalizeSpeed(received);
            renderDl();
            var blob = new Blob(chunks);
            var a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 1000);
            stopSpeed();
            hideProgress();
            return;
          }
          chunks.push(r.value);
          received += r.value.length;
          return pump();
        });
      }
      return pump();
    }).catch(function(){
      stopSpeed();
      hideProgress();
      alert('下载失败，请检查网络后重试');
    });
  });

  // 删除（文件或目录）：事件委托，确认后 POST，成功后回当前目录
  document.addEventListener('click', function(e) {
    var el = e.target;
    while (el && !(el.classList && el.classList.contains('del'))) el = el.parentNode;
    if (!el) return;
    var name = el.getAttribute('data-name');
    var type = el.getAttribute('data-type');
    var dir = el.getAttribute('data-dir');
    var full = dir ? dir + '/' + name : name;
    if (type === 'dir') {
      if (!confirm('确定要删除整个目录 "' + full + '" 及其中的所有内容吗？此操作不可恢复！')) return;
    } else {
      if (!confirm('确定要删除文件 "' + full + '" 吗？此操作不可恢复。')) return;
    }
    var xhr = new XMLHttpRequest();
    xhr.open('POST', '/delete?file=' + encodeURIComponent(full) + '&type=' + type, true);
    xhr.onload = function() {
      if (xhr.status === 200) { location.href = '/'; }
      else { alert('删除失败（HTTP ' + xhr.status + '），请重试'); }
    };
    xhr.onerror = function(){ alert('删除失败，请检查网络后重试'); };
    xhr.send();
  });
</script>
</body>
</html>
"""


def fmt_size(n):
    # 人性化文件大小显示
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{int(n)} B"


class Handler(BaseHTTPRequestHandler):
    server_version = "RK3568FileServer/2.0"

    # ---------- 工具方法 ----------
    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _safe_rel(self, raw):
        # 规范化相对路径（允许 / 分隔），逐段校验，拒绝绝对路径/穿越/特殊字符
        if not raw:
            return ""
        raw = raw.replace("\\", "/")
        if raw.startswith("/") or len(raw) > 1024:
            return None
        parts = raw.split("/")
        for p in parts:
            if not p or p in (".", "..") or re.search(r"[:]|[\x00-\x1f]", p):
                return None
        return raw

    def _join(self, rel):
        # 拼接并确保落在 ROOT 内
        base = os.path.realpath(ROOT)
        p = os.path.realpath(os.path.join(base, rel)) if rel else base
        if p != base and not p.startswith(base + os.sep):
            return None
        return p

    def _list_entries(self, cur):
        # 枚举当前目录条目（目录排前、按名称排序）
        base = self._join(cur)
        if base is None:
            return None, "路径无效"
        if not os.path.isdir(base):
            return None, "目录不存在"
        entries = []
        try:
            for name in sorted(os.listdir(base)):
                full = os.path.join(base, name)
                if os.path.isdir(full):
                    entries.append((name, True, 0, 0))
                else:
                    try:
                        st = os.stat(full)
                        entries.append((name, False, st.st_size, int(st.st_mtime)))
                    except OSError:
                        entries.append((name, False, 0, 0))
        except OSError as e:
            return None, str(e)
        entries.sort(key=lambda x: (not x[1], x[0].lower()))
        return entries, None

    def _crumbs(self, cur):
        # 面包屑：根 -> 逐级目录
        parts = [("根目录", "")]
        seg = ""
        for p in cur.split("/"):
            if not p:
                continue
            seg = p if not seg else seg + "/" + p
            parts.append((p, seg))
        return parts

    # ---------- 页面 ----------
    def _render_list(self, cur="", msg=None, err=None):
        entries, err2 = self._list_entries(cur)
        if err2:
            err = err2
            entries = []
        parts = [PAGE_HEAD.replace("{ROOT}", html.escape(ROOT))]
        if msg:
            parts.append(f'<div class="msg ok">&#10003; {html.escape(msg)}</div>')
        if err:
            parts.append(f'<div class="msg err">&#9888; {html.escape(err)}</div>')

        # 面包屑
        crumb_parts = ['<div class="crumb">']
        for label, seg in self._crumbs(cur):
            if seg == cur:
                crumb_parts.append(f'<span class="cur">{html.escape(label)}</span>')
            else:
                q = urllib.parse.quote(seg)
                crumb_parts.append(f'<a href="/?dir={q}">{html.escape(label)}</a> &rsaquo; ')
        crumb_parts.append("</div>")
        parts.append("".join(crumb_parts))

        parts.append(f"""
  <div class="card rise d2">
    <h2><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 8 5-5 5 5"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/></svg>上传<span class="h2-sub">支持整个文件夹</span></h2>
    <div class="drop" id="drop">
      <div>点击选择<b>文件</b>或<b>文件夹</b>，或将文件拖拽到此处</div>
      <input type="file" name="files" id="fileInput" multiple>
      <input type="file" name="files" id="dirInput" webkitdirectory multiple>
      <div id="fileList"></div>
    </div>
    <button type="button" class="btn" id="uploadBtn" onclick="doUpload()">开始上传</button>
  </div>
  <div class="card rise d3">
    <div class="sec-head">
      <h2><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>当前目录</h2>
      <span class="count">{len(entries)} 项</span>
    </div>
    <table>
      <tr><th>名称</th><th>大小</th><th>修改时间</th><th>操作</th></tr>
""")
        if not entries:
            parts.append('<tr><td colspan="4" class="empty">目录为空</td></tr>')
        for name, is_dir, size, mtime in entries:
            name_html = html.escape(name)
            url = urllib.parse.quote(name)
            data_name = html.escape(name, quote=True)
            data_dir = html.escape(cur, quote=True)
            if is_dir:
                # 目录：可进入 + 打包下载
                subdir = (cur + "/" + name) if cur else name
                sub_q = urllib.parse.quote(subdir)
                parts.append(
                    f'<tr><td class="folder"><a href="/?dir={sub_q}"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>{name_html}</a></td>'
                    f'<td class="size">-</td><td class="time">-</td>'
                    f'<td><a class="zip dl" href="/download?file={urllib.parse.quote(subdir)}&amp;type=dir" data-file="{data_name}.zip">打包下载</a>'
                    f'<a class="del" href="javascript:void(0)" data-name="{data_name}" data-dir="{data_dir}" data-type="dir">删除</a></td></tr>'
                )
            else:
                t = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M") if mtime else "-"
                rel = (cur + "/" + name) if cur else name
                rel_q = urllib.parse.quote(rel)
                parts.append(
                    f'<tr><td>{name_html}</td><td class="size">{fmt_size(size)}</td><td class="time">{t}</td>'
                    f'<td><a class="dl" href="/download?file={rel_q}" data-file="{data_name}">下载</a>'
                    f'<a class="del" href="javascript:void(0)" data-name="{data_name}" data-dir="{data_dir}" data-type="file">删除</a></td></tr>'
                )
        parts.append("</table></div>")
        parts.append(PAGE_TAIL.replace("{CURRENT_DIR}", json.dumps(cur)))
        self._send(200, "".join(parts))

    # ---------- 上传 ----------
    def _upload(self, cur=""):
        import cgi  # 仅上传时加载（Python 3.8 保留该模块）
        cur = self._safe_rel(cur)
        if cur is None:
            self._send(400, "Bad Request")
            return
        ctype = self.headers.get("Content-Type", "")
        if not ctype.startswith("multipart/form-data"):
            self._send(400, "Bad Request: not multipart")
            return
        try:
            form = cgi.FieldStorage(
                fp=self.rfile,
                headers=self.headers,
                environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": ctype},
            )
        except Exception as e:
            self._render_list(cur=cur, err=f"解析上传数据失败: {e}")
            return
        saved = []
        errors = []
        items = form["files"] if "files" in form else None
        if items is None:
            self._render_list(cur=cur, err="没有收到文件，请选择文件或文件夹后重试")
            return
        if not isinstance(items, list):
            items = [items]
        for item in items:
            if not item.filename:
                continue
            # 文件名可能带相对路径（目录上传：dir/sub/a.txt）
            raw = item.filename.replace("\\", "/")
            if not raw or raw.startswith("/") or len(raw) > 2048:
                errors.append(f"文件名无效: {html.escape(raw[:60])}")
                continue
            parts = raw.split("/")
            clean = []
            ok = True
            for p in parts:
                if not p or p in (".", "..") or re.search(r"[:]|[\x00-\x1f]", p) or len(p) > MAX_NAME_LEN:
                    ok = False
                    break
                clean.append(p)
            if not ok:
                errors.append(f"{html.escape(raw[:60])}: 文件名含非法路径")
                continue
            rel = "/".join(clean)
            dest_rel = (cur + "/" + rel) if cur else rel
            dest = self._join(dest_rel)
            if dest is None:
                errors.append(f"{html.escape(raw[:60])}: 路径越界")
                continue
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as out:
                    if hasattr(item.file, "read"):
                        shutil.copyfileobj(item.file, out, 1024 * 1024)
                    else:
                        out.write(item.value if isinstance(item.value, bytes) else str(item.value).encode("utf-8"))
                os.chmod(dest, 0o644)
                saved.append(rel)
            except OSError as e:
                errors.append(f"{html.escape(rel)}: {e}")
        if saved:
            # PRG：上传成功则 303 跳回首页，避免停留在 /upload
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._render_list(cur=cur, err=(errors[0] if errors else "没有收到文件，请选择文件后重试"))

    # ---------- 下载 ----------
    def _download(self, rel, is_dir=False):
        rel = self._safe_rel(rel)
        if rel is None:
            self._send(400, "Bad Request")
            return
        full = self._join(rel)
        if full is None:
            self._send(403, "Forbidden")
            return
        if is_dir:
            self._download_dir(rel, full)
        else:
            self._download_file(rel, full)

    def _download_file(self, rel, full):
        if not os.path.isfile(full):
            self._send(404, "Not Found")
            return
        name = os.path.basename(full)
        disp = f"attachment; filename=\"{name.encode('ascii', 'replace').decode()}\"; filename*=UTF-8''{urllib.parse.quote(name)}"
        try:
            size = os.path.getsize(full)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", disp)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with open(full, "rb") as f:
                shutil.copyfileobj(f, self.wfile, 1024 * 1024)
        except (OSError, ConnectionError, BrokenPipeError):
            pass

    def _download_dir(self, rel, full):
        # 目录打包为 zip 流式返回
        if not os.path.isdir(full):
            self._send(404, "Not Found")
            return
        name = os.path.basename(full.rstrip("/")) or "dir"
        disp = f"attachment; filename=\"{name.encode('ascii', 'replace').decode()}.zip\"; filename*=UTF-8''{urllib.parse.quote(name)}.zip"
        # 用临时文件打包，避免大目录占用内存
        tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        tmp.close()
        try:
            with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, dirs, files in os.walk(full):
                    dirs.sort()
                    files.sort()
                    for fname in files:
                        fp = os.path.join(root, fname)
                        arc = os.path.relpath(fp, full)
                        zf.write(fp, arc)
            size = os.path.getsize(tmp.name)
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", disp)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with open(tmp.name, "rb") as f:
                shutil.copyfileobj(f, self.wfile, 1024 * 1024)
        except (OSError, ConnectionError, BrokenPipeError):
            pass
        finally:
            try:
                os.remove(tmp.name)
            except OSError:
                pass

    # ---------- 删除 ----------
    def _delete(self, rel, is_dir=False):
        rel = self._safe_rel(rel)
        if rel is None:
            self._send(400, "Bad Request")
            return
        full = self._join(rel)
        if full is None:
            self._send(403, "Forbidden")
            return
        if is_dir:
            if not os.path.isdir(full):
                self._render_list(err=f"目录不存在: {html.escape(rel)}")
                return
            try:
                shutil.rmtree(full)
                self._render_list(msg=f"已删除目录: {html.escape(rel)}")
            except OSError as e:
                self._render_list(err=f"删除失败: {e}")
        else:
            if not os.path.isfile(full):
                self._render_list(err=f"文件不存在: {html.escape(rel)}")
                return
            try:
                os.remove(full)
                self._render_list(msg=f"已删除: {html.escape(rel)}")
            except OSError as e:
                self._render_list(err=f"删除失败: {e}")

    # ---------- 路由 ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html", "/upload"):
            qs = urllib.parse.parse_qs(parsed.query)
            self._render_list(cur=qs.get("dir", [""])[0])
        elif parsed.path == "/download":
            qs = urllib.parse.parse_qs(parsed.query)
            rel = qs.get("file", [""])[0]
            is_dir = qs.get("type", [""])[0] == "dir"
            self._download(rel, is_dir)
        else:
            self._send(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/upload":
            qs = urllib.parse.parse_qs(parsed.query)
            self._upload(cur=qs.get("dir", [""])[0])
        elif parsed.path == "/delete":
            qs = urllib.parse.parse_qs(parsed.query)
            rel = qs.get("file", [""])[0]
            is_dir = qs.get("type", [""])[0] == "dir"
            self._delete(rel, is_dir)
        else:
            self._send(404, "Not Found")

    def log_message(self, fmt, *args):
        # 精简访问日志
        sys.stderr.write(f"{self.log_date_time_string()} - {fmt % args}\n")


if __name__ == "__main__":
    if not os.path.isdir(ROOT):
        os.makedirs(ROOT, exist_ok=True)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"File server started on http://{HOST}:{PORT}  (root: {ROOT})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
