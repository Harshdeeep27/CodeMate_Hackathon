import os
import shlex
import shutil
import glob
import psutil
import requests
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

class TerminalError(Exception):
    pass

class TerminalBackend:
    def __init__(self, root_dir: str = None):
        self.root = os.path.abspath(root_dir) if root_dir else os.getcwd()
        self.cwd = self.root
        os.makedirs(self.root, exist_ok=True)
        self.commands = {
            'ls': self.cmd_ls,
            'pwd': self.cmd_pwd,
            'cd': self.cmd_cd,
            'mkdir': self.cmd_mkdir,
            'rm': self.cmd_rm,
            'cat': self.cmd_cat,
            'touch': self.cmd_touch,
            'mv': self.cmd_mv,
            'cp': self.cmd_cp,
            'ps': self.cmd_ps,
            'top': self.cmd_top,
            'help': self.cmd_help,
            'exit': self.cmd_exit,
            'reset': self.cmd_reset,
            'ai': self.cmd_ai,
        }

    def _abs_path(self, path: str) -> str:
        candidate = os.path.abspath(os.path.join(self.cwd, path)) if not os.path.isabs(path) else os.path.abspath(path)
        if not candidate.startswith(self.root):
            raise TerminalError(f"Access denied: {path}")
        return candidate

    def _glob_expand(self, pattern: str):
        if any(ch in pattern for ch in ['*', '?', '[']):
            search = os.path.join(self.cwd, pattern)
            return [p for p in glob.glob(search) if p.startswith(self.root)]
        return [self._abs_path(pattern)]

    def cmd_ls(self, args):
        path = self._abs_path(args[0]) if args else self.cwd
        if os.path.isdir(path):
            return "\n".join(sorted([f"{e}/" if os.path.isdir(os.path.join(path, e)) else e for e in os.listdir(path)]))
        elif os.path.isfile(path):
            return os.path.basename(path)
        else:
            raise TerminalError(f"No such file or directory: {path}")

    def cmd_pwd(self, args):
        rel = os.path.relpath(self.cwd, self.root)
        return '/' if rel == '.' else f"/{rel}"

    def cmd_cd(self, args):
        target = self.root if not args or args[0] == '~' else args[0]
        target_abs = self._abs_path(target)
        if not os.path.isdir(target_abs):
            raise TerminalError(f"No such directory: {target}")
        self.cwd = target_abs
        return ""

    def cmd_mkdir(self, args):
        if not args: raise TerminalError("mkdir: missing operand")
        path = self._abs_path(args[0])
        os.makedirs(path, exist_ok=True)
        return ""

    def cmd_rm(self, args):
        if not args: raise TerminalError("rm: missing operand")
        recursive = False
        files = []
        for arg in args:
            if arg == '-r':
                recursive = True
            else:
                files.append(arg)
        out = []
        for t in files:
            matches = self._glob_expand(t)
            if not matches:
                raise TerminalError(f"rm: cannot remove '{t}': No such file or directory")
            for m in matches:
                try:
                    if os.path.isdir(m):
                        if not recursive:
                            raise TerminalError(f"rm: cannot remove '{t}': Is a directory")
                        shutil.rmtree(m)
                        out.append(f"removed directory {m}")
                    else:
                        os.remove(m)
                        out.append(f"removed file {m}")
                except FileNotFoundError:
                    raise TerminalError(f"rm: cannot remove '{t}': No such file or directory")
        return "\n".join(out)

    def cmd_cat(self, args):
        if not args: raise TerminalError("cat: missing file operand")
        path = self._abs_path(args[0])
        if not os.path.isfile(path):
            raise TerminalError(f"cat: {args[0]}: No such file")
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()

    def cmd_touch(self, args):
        if not args: raise TerminalError("touch: missing file operand")
        path = self._abs_path(args[0])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'a'):
            os.utime(path, None)
        return ""

    def cmd_mv(self, args):
        if len(args) < 2: raise TerminalError("mv: missing operand")
        src, dst = self._abs_path(args[0]), self._abs_path(args[1])
        if not os.path.exists(src):
            raise TerminalError(f"mv: cannot stat '{args[0]}': No such file or directory")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        return ""

    def cmd_cp(self, args):
        if len(args) < 2: raise TerminalError("cp: missing operand")
        src, dst = self._abs_path(args[0]), self._abs_path(args[1])
        if not os.path.exists(src):
            raise TerminalError(f"cp: cannot stat '{args[0]}': No such file or directory")
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        return ""

    def cmd_ps(self, args):
        lines = [f"{'PID':<6} {'USER':<20} {'NAME':<25}"]
        for p in psutil.process_iter(['pid', 'name', 'username']):
            try:
                pid = p.info.get('pid', '-')
                user = p.info.get('username', '-') or "-"
                name = p.info.get('name', '-') or "-"
                lines.append(f"{pid:<6} {user:<20} {name:<25}")
            except: continue
        return "\n".join(lines)

    def cmd_top(self, args):
        vm = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=0.1)
        return f"CPU%: {cpu}%\nMemory: total={vm.total//(1024**2)}MB, used={vm.used//(1024**2)}MB, available={vm.available//(1024**2)}MB, percent={vm.percent}%"

    def cmd_help(self, args):
        return "Available commands: " + ", ".join(sorted(self.commands.keys()))

    def cmd_exit(self, args):
        raise SystemExit()

    def cmd_reset(self, args):
        for entry in os.listdir(self.root):
            path = os.path.join(self.root, entry)
            try:
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
            except:
                continue
        self.cwd = self.root
        return "Terminal reset."

    # ---------------- AI Integration ----------------
    def _ai_generate_command(self, prompt: str) -> str:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": GEMINI_API_KEY
        }
        data = {
            "contents": [{
                "parts": [{
                    "text": f"Convert this instruction to a Linux command: {prompt}. Provide only the command without any explanation."
                }]
            }],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 100
            }
        }
        try:
            r = requests.post(url, headers=headers, json=data)
            r.raise_for_status()
            resp = r.json()
            
            if not resp:
                return "Error: Empty response from AI service"
                
            if "error" in resp:
                error_msg = resp["error"].get("message", "Unknown error occurred")
                return f"AI service error: {error_msg}"
                
            if "candidates" in resp and resp["candidates"]:
                candidate = resp["candidates"][0]
                if "content" in candidate and "parts" in candidate["content"]:
                    command_text = candidate["content"]["parts"][0]["text"]
                    return command_text.strip()
                return "Error: Unexpected response format from AI service"
            return "AI service did not return any suggestions"
            
        except requests.exceptions.RequestException as e:
            return f"Network error while contacting AI service: {str(e)}"
        except ValueError as e:
            return f"Error parsing AI service response: {str(e)}"
        except Exception as e:
            return f"Unexpected error in AI processing: {str(e)}"

    def cmd_ai(self, args):
        if not args:
            raise TerminalError("ai: missing prompt")
        prompt = " ".join(args)
        suggestion = self._ai_generate_command(prompt)
        return f"AI suggestion: {suggestion}"

    # ---------------- Command execution parser ----------------
    def parse_and_run(self, raw: str) -> Dict[str, Any]:
        raw = raw.strip()
        if not raw:
            return {'success': True, 'output': '', 'error': '', 'cwd': self.cmd_pwd([])}
        output_lines = []
        errors = []
        success = True
        commands = []
        for part in raw.splitlines():
            commands.extend([cmd.strip() for cmd in part.split(';') if cmd.strip()])
        for line in commands:
            try:
                parts = shlex.split(line)
            except Exception as e:
                errors.append(f"Parse error: {e} in line '{line}'")
                success = False
                continue
            if not parts:
                continue
            cmd, args = parts[0], parts[1:]
            if cmd in self.commands:
                try:
                    result = self.commands[cmd](args)
                    if result:
                        output_lines.append(result)
                except TerminalError as te:
                    errors.append(str(te))
                    success = False
                except SystemExit:
                    output_lines.append('__exit__')
                    break
                except Exception as e:
                    errors.append(f"Internal error: {e}")
                    success = False
            else:
                errors.append(f"Unknown command: {cmd}. Try 'help'.")
                success = False
        return {'success': success, 'output': "\n".join(output_lines), 'error': "\n".join(errors), 'cwd': self.cmd_pwd([])}
