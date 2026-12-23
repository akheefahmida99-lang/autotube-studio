from pathlib import Path
import re, json, statistics, importlib.util

ENGINE_INFO = [
 ("yt-audit","Channel Audit","Channel checklist and evidence-based audit"),
 ("yt-chapters","Chapter Generator","Create chapter timestamps from timestamped transcript"),
 ("yt-comment","Comment Manager","Triage comments and draft replies"),
 ("yt-edit","Edit Decision List","Find dead air, filler and repeated starts in transcript"),
 ("yt-package","Title & Thumbnail","Lint title and thumbnail pairing"),
 ("yt-plan","Content Planner","Build a realistic weekly publishing plan"),
 ("yt-retention","Retention Analyzer","Analyze exported audience-retention CSV"),
 ("yt-script","Script Writer","Draft a script outline and hook candidates"),
 ("yt-seo","YouTube SEO","Draft description, queries and relevant tags"),
 ("yt-shorts","Shorts Finder","Find self-contained short segments in transcript"),
 ("yt-viral","Viral Research","Compare videos against each channel's median"),
]

class EngineManager:
    def __init__(self, root: Path):
        self.root = root
        self.skills = root / "skills"

    def list_engines(self):
        return [{"id": i, "name": n, "description": d, "mode": "rules/offline"} for i,n,d in ENGINE_INFO]

    def _load(self, rel, name):
        path = self.skills / rel / name
        spec = importlib.util.spec_from_file_location("autotube_" + path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def run(self, engine_id, prompt, context):
        if engine_id not in {x[0] for x in ENGINE_INFO}:
            raise KeyError(f"Unknown engine: {engine_id}")
        p = (prompt or "").strip()
        c = context or {}
        if engine_id == "yt-package":
            title = c.get("title") or p
            thumb = c.get("thumbnail", "")
            if not title: raise ValueError("Enter a video title.")
            m = self._load("yt-package","title.py")
            return m.check(title, thumb)
        if engine_id == "yt-script":
            idea = p or c.get("idea","")
            if not idea: raise ValueError("Enter a video idea.")
            hooks = [
                f"আপনি কি জানেন {idea} কেন কাজ করছে না?",
                f"{idea} নিয়ে ৩টি ভুল যা নতুন ক্রিয়েটররা করেন",
                f"{idea} শুরু করার আগে এই বিষয়টি বুঝুন",
                f"আমি {idea} পরীক্ষা করে যা শিখেছি",
                f"{idea} সহজ করার বাস্তব পদ্ধতি"
            ]
            m = self._load("yt-script","hookscore.py")
            scored = []
            for h in hooks:
                parts, verdict, formula, hits = m.score(h)
                scored.append({"hook":h,"score":verdict,"band":m.band(verdict),"formula":formula})
            scored.sort(key=lambda x:x["score"], reverse=True)
            return {"notice":"Offline rule-based draft; not generative AI.", "top_hooks":scored[:2],
                    "outline":[{"beat":"Hook (0-15s)","on_screen":"Show the result or problem immediately."},
                    {"beat":"Turn (15-45s)","on_screen":"Explain what the viewer will learn."},
                    {"beat":"Body","on_screen":"One clear idea per beat; show evidence."},
                    {"beat":"Payoff","on_screen":"Deliver the promised result."},
                    {"beat":"Close","on_screen":"One relevant call to action."}]}
        if engine_id == "yt-edit":
            transcript = c.get("transcript", p)
            if not transcript: raise ValueError("Paste SRT/VTT transcript text in context.transcript.")
            m = self._load("yt-edit","deadair.py")
            import tempfile
            with tempfile.NamedTemporaryFile("w", suffix=".srt", encoding="utf-8", delete=False) as fh:
                fh.write(transcript)
                temp_name = fh.name
            try:
                cues = m.load(temp_name)
            finally:
                Path(temp_name).unlink(missing_ok=True)
            if not cues:
                raise ValueError("No SRT/VTT cues found. Paste a timestamped transcript.")
            cuts = []
            for i, (start, end, spoken) in enumerate(cues):
                if m.FILLER_ONLY.match(spoken):
                    cuts.append({"kind":"FILLER","start":start,"end":end,"why":spoken[:48]})
                if i:
                    gap = start - cues[i-1][1]
                    if gap > 0.45:
                        cuts.append({"kind":"DEAD","start":round(cues[i-1][1]+0.225,3),
                                     "end":round(start-0.225,3),"why":f"{gap:.2f}s gap"})
            return {"duration_seconds":cues[-1][1],"cuts":cuts,
                    "notice":"Edit decision list only; it does not modify video files."}
        if engine_id == "yt-chapters":
            transcript = c.get("transcript", p)
            if not transcript: raise ValueError("Paste timestamped transcript.")
            lines=[]
            for line in transcript.splitlines():
                m=re.match(r"\s*(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)",line)
                if m: lines.append({"timestamp":m.group(1),"label":m.group(2).strip()[:70]})
            if not lines: raise ValueError("No timestamped lines found. Use lines like 00:00 Intro.")
            return {"chapters":lines}
        if engine_id == "yt-comment":
            comments=[x.strip(" -•") for x in p.splitlines() if x.strip()]
            buckets={"questions":[],"corrections":[],"praise":[],"possible_bait":[]}
            for x in comments:
                low=x.lower()
                if "?" in x: buckets["questions"].append(x)
                elif any(w in low for w in ["wrong","ভুল","incorrect","fact"]): buckets["corrections"].append(x)
                elif any(w in low for w in ["great","love","ভালো","ধন্যবাদ","nice"]): buckets["praise"].append(x)
                else: buckets["possible_bait"].append(x)
            return {"counts":{k:len(v) for k,v in buckets.items()},"groups":buckets,
                    "notice":"Classification is heuristic. Review before replying; no comments are posted."}
        if engine_id == "yt-plan":
            if not p: raise ValueError("Enter your niche, available hours and existing drafts.")
            return {"plan":[
              {"day":"Day 1","format":"Long video","task":f"Main video about: {p}"},
              {"day":"Day 3","format":"Short","task":"Extract one self-contained moment from the main video."},
              {"day":"Day 5","format":"Short / follow-up","task":"Answer a repeated audience question."}],
              "note":"Confirm your available hours and channel analytics before scheduling."}
        if engine_id == "yt-seo":
            if not p: raise ValueError("Enter the video topic.")
            words=re.findall(r"[\w'-]+",p.lower())
            tags=list(dict.fromkeys(words))[:15]
            return {"description":f"{p}\n\nএই ভিডিওতে {p} সম্পর্কে মূল বিষয়গুলো সহজভাবে আলোচনা করা হয়েছে।\n\nআপনার প্রশ্ন বা অভিজ্ঞতা কমেন্টে জানান।",
                    "suggested_queries":[p, f"{p} কীভাবে করবেন", f"{p} বাংলা"],
                    "tags":tags,"notice":"Search suggestions are drafts, not keyword-volume research."}
        if engine_id == "yt-audit":
            return {"checklist":["Channel positioning and target viewer are clear","Recent titles make a specific promise","Thumbnails are readable on a phone","First 15 seconds deliver the title promise","Descriptions include accurate context and links","Upload cadence matches creator capacity","Review analytics before changing strategy"],
                    "input_needed":"Provide channel URL and recent video/analytics data for a real audit.",
                    "notice":"No channel data was fetched; this is a checklist only."}
        if engine_id == "yt-shorts":
            transcript=c.get("transcript",p)
            if not transcript: raise ValueError("Paste a transcript with timestamps.")
            spans=[]
            for line in transcript.splitlines():
                m=re.match(r"\s*(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)",line)
                if m: spans.append({"start":m.group(1),"opening":m.group(2)[:180]})
            return {"candidate_openings":spans[:5],"notice":"These are candidate starts only. Confirm each clip is 20–55 seconds and self-contained."}
        if engine_id == "yt-retention":
            csv_text=c.get("csv",p)
            rows=[]
            for line in csv_text.splitlines():
                vals=re.findall(r"\d+(?:\.\d+)?",line.replace("%",""))
                if len(vals)>=2: rows.append((float(vals[0]),float(vals[1])))
            if len(rows)<3: raise ValueError("Paste at least 3 CSV data rows: position, retention%.")
            drops=[{"from":rows[i-1][0],"to":rows[i][0],"lost":round(rows[i-1][1]-rows[i][1],2)} for i in range(1,len(rows))]
            biggest=max(drops,key=lambda x:x["lost"])
            return {"points":len(rows),"start_retention":rows[0][1],"end_retention":rows[-1][1],"largest_drop":biggest,
                    "notice":"Simple adjacent-point comparison; export format and duration need verification."}
        if engine_id == "yt-viral":
            try: data=json.loads(c.get("videos_json",p))
            except Exception: raise ValueError('Provide JSON list: [{"channel":"Name","title":"...","views":1234}, ...]')
            by={}
            for v in data: by.setdefault(v.get("channel","?"),[]).append(v)
            out=[]; skipped=[]
            for channel, vids in by.items():
                if len(vids)<4: skipped.append({"channel":channel,"videos":len(vids)}); continue
                med=statistics.median(float(v.get("views",0)) for v in vids) or 1
                for v in vids:
                    out.append({"channel":channel,"title":v.get("title",""),"views":v.get("views",0),"median":med,"multiple":round(float(v.get("views",0))/med,2)})
            return {"ranked":sorted(out,key=lambda x:x["multiple"],reverse=True),"skipped_channels":skipped}
        raise KeyError(engine_id)
