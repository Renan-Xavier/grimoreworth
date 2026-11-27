using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Grimoreworth")]
[assembly: AssemblyDescription("Grimoreworth: Grimorio de Mercado para Profissoes - WoW Forever")]
[assembly: AssemblyProduct("Grimoreworth")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

namespace GrimoreworthHost
{
    internal sealed class DiscoveredWowInfo
    {
        public bool Found;
        public string AuctionatorPath;
        public string SyndicatorPath;
        public string AccountName;
        public string ModifiedIso;
    }

    internal static class Program
    {
        private static readonly Dictionary<string, byte[]> Assets =
            new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);

        private static TcpListener _listener;
        private static volatile bool _running = true;
        private static int _boundPort = 0;
        private static NotifyIcon _trayIcon;

        private static string PortFilePath
        {
            get { return Path.Combine(Path.GetTempPath(), "Grimoreworth_ActivePort.txt"); }
        }

        [STAThread]
        private static int Main(string[] args)
        {
            bool noBrowser = false;
            if (args != null)
            {
                for (int i = 0; i < args.Length; i++)
                {
                    if (string.Equals(args[i], "--no-browser", StringComparison.OrdinalIgnoreCase))
                    {
                        noBrowser = true;
                    }
                }
            }

            bool createdNew;
            using (Mutex mutex = new Mutex(true, "Local\\Grimoreworth_WoWForever_AppMutex", out createdNew))
            {
                if (!createdNew)
                {
                    int existingPort = ReadExistingPort();
                    if (existingPort > 0 && !noBrowser)
                    {
                        OpenBrowser("http://127.0.0.1:" + existingPort + "/");
                    }
                    return 0;
                }

                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);

                try
                {
                    LoadEmbeddedAssets();
                    _boundPort = StartLoopbackServer();
                    WriteActivePort(_boundPort);
                }
                catch (Exception ex)
                {
                    MessageBox.Show(
                        "Falha ao iniciar o Grimoreworth / Failed to start Grimoreworth:\n\n" + ex.Message,
                        "Grimoreworth",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return 1;
                }

                string url = "http://127.0.0.1:" + _boundPort + "/";
                SetupTrayIcon(url);

                if (!noBrowser)
                {
                    OpenBrowser(url);
                }

                Application.Run();

                Cleanup();
                return 0;
            }
        }

        private static void Cleanup()
        {
            _running = false;
            try
            {
                if (_listener != null) _listener.Stop();
            }
            catch { }

            try
            {
                if (_trayIcon != null)
                {
                    _trayIcon.Visible = false;
                    _trayIcon.Dispose();
                }
            }
            catch { }

            try
            {
                if (File.Exists(PortFilePath)) File.Delete(PortFilePath);
            }
            catch { }
        }

        private static int ReadExistingPort()
        {
            try
            {
                if (File.Exists(PortFilePath))
                {
                    string txt = File.ReadAllText(PortFilePath).Trim();
                    int p;
                    if (int.TryParse(txt, out p) && p > 1024 && p < 65535)
                    {
                        return p;
                    }
                }
            }
            catch { }
            return 0;
        }

        private static void WriteActivePort(int port)
        {
            try
            {
                File.WriteAllText(PortFilePath, port.ToString());
            }
            catch { }
        }

        private static void OpenBrowser(string url)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = url,
                    UseShellExecute = true
                };
                Process.Start(psi);
            }
            catch { }
        }

        private static void SetupTrayIcon(string url)
        {
            ContextMenu menu = new ContextMenu();
            MenuItem openItem = new MenuItem("Abrir Grimoreworth / Open in Browser");
            openItem.Click += delegate { OpenBrowser(url); };

            MenuItem exitItem = new MenuItem("Sair / Exit Grimoreworth");
            exitItem.Click += delegate
            {
                Cleanup();
                Application.Exit();
            };

            menu.MenuItems.Add(openItem);
            menu.MenuItems.Add("-");
            menu.MenuItems.Add(exitItem);

            Icon appIcon = null;
            try
            {
                appIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch { }

            _trayIcon = new NotifyIcon();
            _trayIcon.Icon = appIcon != null ? appIcon : SystemIcons.Application;
            _trayIcon.Text = "Grimoreworth — WoW Forever";
            _trayIcon.ContextMenu = menu;
            _trayIcon.Visible = true;
            _trayIcon.DoubleClick += delegate { OpenBrowser(url); };
        }

        private static void LoadEmbeddedAssets()
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            Stream resStream = asm.GetManifestResourceStream("WebBundle.zip");
            if (resStream == null)
            {
                throw new InvalidOperationException("Recurso interno WebBundle.zip nao encontrado.");
            }

            using (resStream)
            using (ZipArchive archive = new ZipArchive(resStream, ZipArchiveMode.Read))
            {
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    if (string.IsNullOrEmpty(entry.Name)) continue;
                    string key = "/" + entry.FullName.Replace('\\', '/').TrimStart('/');
                    using (Stream es = entry.Open())
                    using (MemoryStream ms = new MemoryStream())
                    {
                        es.CopyTo(ms);
                        Assets[key] = ms.ToArray();
                    }
                }
            }
        }

        private static int StartLoopbackServer()
        {
            int[] preferredPorts = new int[] { 3041, 3042, 3043, 3044, 3045, 3046, 0 };
            TcpListener bound = null;
            int chosenPort = 0;

            for (int i = 0; i < preferredPorts.Length; i++)
            {
                int candidate = preferredPorts[i];
                try
                {
                    TcpListener tl = new TcpListener(IPAddress.Loopback, candidate);
                    tl.Start();
                    bound = tl;
                    chosenPort = ((IPEndPoint)tl.LocalEndpoint).Port;
                    break;
                }
                catch
                {
                    // Port busy, try next
                }
            }

            if (bound == null)
            {
                throw new InvalidOperationException("Nao foi possivel abrir porta local em 127.0.0.1.");
            }

            _listener = bound;
            Thread acceptThread = new Thread(AcceptLoop);
            acceptThread.IsBackground = true;
            acceptThread.Start();
            return chosenPort;
        }

        private static void AcceptLoop()
        {
            while (_running)
            {
                try
                {
                    TcpClient client = _listener.AcceptTcpClient();
                    ThreadPool.QueueUserWorkItem(HandleClient, client);
                }
                catch
                {
                    if (!_running) break;
                }
            }
        }

        private static void HandleClient(object state)
        {
            TcpClient client = (TcpClient)state;
            using (client)
            {
                client.ReceiveTimeout = 5000;
                client.SendTimeout = 10000;
                try
                {
                    using (NetworkStream stream = client.GetStream())
                    {
                        string requestLine = ReadRequestLine(stream);
                        if (string.IsNullOrEmpty(requestLine)) return;

                        string[] parts = requestLine.Split(' ');
                        if (parts.Length < 2) return;

                        string method = parts[0].ToUpperInvariant();
                        string rawTarget = parts[1];

                        // Drain remaining HTTP headers
                        DrainHeaders(stream);

                        if (method != "GET" && method != "HEAD")
                        {
                            WriteResponse(stream, "405 Method Not Allowed", "text/plain", Encoding.UTF8.GetBytes("Method Not Allowed"), method == "HEAD");
                            return;
                        }

                        int qIdx = rawTarget.IndexOf('?');
                        string urlPath = qIdx >= 0 ? rawTarget.Substring(0, qIdx) : rawTarget;
                        urlPath = Uri.UnescapeDataString(urlPath);

                        if (string.Equals(urlPath, "/api/__health", StringComparison.OrdinalIgnoreCase))
                        {
                            byte[] okBytes = Encoding.UTF8.GetBytes("{\"ok\":true}");
                            WriteResponse(stream, "200 OK", "application/json; charset=utf-8", okBytes, method == "HEAD");
                            return;
                        }

                        if (string.Equals(urlPath, "/api/local-wow-info", StringComparison.OrdinalIgnoreCase))
                        {
                            DiscoveredWowInfo info = DiscoverLocalWow();
                            string json;
                            if (info.Found)
                            {
                                json = string.Format(
                                    "{{\"found\":true,\"auctionatorPath\":\"{0}\",\"accountName\":\"{1}\",\"modifiedIso\":\"{2}\",\"hasSyndicator\":{3}}}",
                                    EscapeJson(info.AuctionatorPath),
                                    EscapeJson(info.AccountName),
                                    EscapeJson(info.ModifiedIso),
                                    !string.IsNullOrEmpty(info.SyndicatorPath) ? "true" : "false"
                                );
                            }
                            else
                            {
                                json = "{\"found\":false}";
                            }
                            WriteResponse(stream, "200 OK", "application/json; charset=utf-8", Encoding.UTF8.GetBytes(json), method == "HEAD");
                            return;
                        }

                        if (string.Equals(urlPath, "/api/local-wow-auctionator", StringComparison.OrdinalIgnoreCase))
                        {
                            DiscoveredWowInfo info = DiscoverLocalWow();
                            if (!info.Found || !File.Exists(info.AuctionatorPath))
                            {
                                WriteResponse(stream, "404 Not Found", "application/json", Encoding.UTF8.GetBytes("{\"found\":false}"), method == "HEAD");
                                return;
                            }
                            byte[] fileBytes = ReadFileShared(info.AuctionatorPath);
                            WriteResponse(stream, "200 OK", "application/octet-stream", fileBytes, method == "HEAD");
                            return;
                        }

                        if (string.Equals(urlPath, "/api/local-wow-syndicator", StringComparison.OrdinalIgnoreCase))
                        {
                            DiscoveredWowInfo info = DiscoverLocalWow();
                            if (!info.Found || string.IsNullOrEmpty(info.SyndicatorPath) || !File.Exists(info.SyndicatorPath))
                            {
                                WriteResponse(stream, "404 Not Found", "text/plain", new byte[0], method == "HEAD");
                                return;
                            }
                            byte[] synBytes = ReadFileShared(info.SyndicatorPath);
                            WriteResponse(stream, "200 OK", "text/plain; charset=utf-8", synBytes, method == "HEAD");
                            return;
                        }

                        ServeStaticAsset(stream, urlPath, method == "HEAD");
                    }
                }
                catch { }
            }
        }

        private static void ServeStaticAsset(NetworkStream stream, string urlPath, bool headOnly)
        {
            if (string.IsNullOrEmpty(urlPath) || urlPath == "/")
            {
                urlPath = "/index.html";
            }

            byte[] payload;
            if (!Assets.TryGetValue(urlPath, out payload))
            {
                string trimmed = urlPath.TrimEnd('/');
                if (!Assets.TryGetValue(trimmed + ".html", out payload) &&
                    !Assets.TryGetValue(trimmed + "/index.html", out payload))
                {
                    if (!Path.HasExtension(urlPath) && Assets.TryGetValue("/index.html", out payload))
                    {
                        urlPath = "/index.html";
                    }
                    else
                    {
                        byte[] nf = Encoding.UTF8.GetBytes("Not Found");
                        WriteResponse(stream, "404 Not Found", "text/plain; charset=utf-8", nf, headOnly);
                        return;
                    }
                }
                else
                {
                    urlPath = "/index.html";
                }
            }

            string mime = GetMimeType(urlPath);
            WriteResponse(stream, "200 OK", mime, payload, headOnly);
        }

        private static string GetMimeType(string path)
        {
            string ext = Path.GetExtension(path).ToLowerInvariant();
            switch (ext)
            {
                case ".html": return "text/html; charset=utf-8";
                case ".js": return "application/javascript; charset=utf-8";
                case ".css": return "text/css; charset=utf-8";
                case ".json": return "application/json; charset=utf-8";
                case ".png": return "image/png";
                case ".jpg":
                case ".jpeg": return "image/jpeg";
                case ".ico": return "image/x-icon";
                case ".svg": return "image/svg+xml";
                case ".woff2": return "font/woff2";
                case ".woff": return "font/woff";
                case ".ttf": return "font/ttf";
                default: return "application/octet-stream";
            }
        }

        private static void WriteResponse(NetworkStream stream, string status, string contentType, byte[] body, bool headOnly)
        {
            StringBuilder sb = new StringBuilder();
            sb.Append("HTTP/1.1 ").Append(status).Append("\r\n");
            sb.Append("Content-Type: ").Append(contentType).Append("\r\n");
            sb.Append("Content-Length: ").Append(body.Length).Append("\r\n");
            sb.Append("Cache-Control: no-cache\r\n");
            sb.Append("Connection: close\r\n\r\n");

            byte[] headerBytes = Encoding.ASCII.GetBytes(sb.ToString());
            stream.Write(headerBytes, 0, headerBytes.Length);
            if (!headOnly && body.Length > 0)
            {
                stream.Write(body, 0, body.Length);
            }
            stream.Flush();
        }

        private static string ReadRequestLine(Stream stream)
        {
            StringBuilder sb = new StringBuilder();
            int prev = -1;
            while (sb.Length < 4096)
            {
                int cur = stream.ReadByte();
                if (cur == -1) break;
                if (prev == '\r' && cur == '\n')
                {
                    if (sb.Length > 0) sb.Length -= 1;
                    break;
                }
                sb.Append((char)cur);
                prev = cur;
            }
            return sb.ToString();
        }

        private static void DrainHeaders(Stream stream)
        {
            int state = 0;
            int safety = 0;
            while (safety < 32768)
            {
                int b = stream.ReadByte();
                if (b == -1) break;
                safety++;
                if (state == 0 && b == '\r') state = 1;
                else if (state == 1 && b == '\n') state = 2;
                else if (state == 2 && b == '\r') state = 3;
                else if (state == 3 && b == '\n') break;
                else state = (b == '\r') ? 1 : 0;
            }
        }

        private static byte[] ReadFileShared(string path)
        {
            using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
            using (MemoryStream ms = new MemoryStream())
            {
                fs.CopyTo(ms);
                return ms.ToArray();
            }
        }

        private static DiscoveredWowInfo DiscoverLocalWow()
        {
            DiscoveredWowInfo best = new DiscoveredWowInfo { Found = false };
            DateTime bestTime = DateTime.MinValue;

            List<string> candidates = new List<string>();

            // Check relative to executable directory (in case user drops Grimoreworth.exe inside WoW folder)
            try
            {
                string exeDir = AppDomain.CurrentDomain.BaseDirectory;
                if (!string.IsNullOrEmpty(exeDir))
                {
                    candidates.Add(exeDir);
                    candidates.Add(Path.Combine(exeDir, "_forever_"));
                    DirectoryInfo parent = Directory.GetParent(exeDir.TrimEnd('\\'));
                    if (parent != null)
                    {
                        candidates.Add(parent.FullName);
                        candidates.Add(Path.Combine(parent.FullName, "_forever_"));
                    }
                }
            }
            catch { }

            // Check all local fixed drives
            try
            {
                DriveInfo[] drives = DriveInfo.GetDrives();
                for (int i = 0; i < drives.Length; i++)
                {
                    if (drives[i].DriveType != DriveType.Fixed || !drives[i].IsReady) continue;
                    string root = drives[i].RootDirectory.FullName;
                    candidates.Add(Path.Combine(root, "World of Warcraft", "_forever_"));
                    candidates.Add(Path.Combine(root, "Games", "World of Warcraft", "_forever_"));
                    candidates.Add(Path.Combine(root, "WoW Forever", "_forever_"));
                    candidates.Add(Path.Combine(root, "WoW Forever"));
                    candidates.Add(Path.Combine(root, "Program Files", "World of Warcraft", "_forever_"));
                    candidates.Add(Path.Combine(root, "Program Files (x86)", "World of Warcraft", "_forever_"));
                }
            }
            catch { }

            for (int i = 0; i < candidates.Count; i++)
            {
                string accountRoot = Path.Combine(candidates[i], "WTF", "Account");
                if (!Directory.Exists(accountRoot)) continue;

                try
                {
                    string[] acctDirs = Directory.GetDirectories(accountRoot);
                    for (int j = 0; j < acctDirs.Length; j++)
                    {
                        string acctName = Path.GetFileName(acctDirs[j]);
                        if (string.Equals(acctName, "SavedVariables", StringComparison.OrdinalIgnoreCase)) continue;
                        string svDir = Path.Combine(acctDirs[j], "SavedVariables");
                        string aucPath = Path.Combine(svDir, "Auctionator.lua");
                        if (File.Exists(aucPath))
                        {
                            DateTime wt = File.GetLastWriteTimeUtc(aucPath);
                            if (!best.Found || wt > bestTime)
                            {
                                bestTime = wt;
                                best.Found = true;
                                best.AuctionatorPath = aucPath;
                                best.AccountName = acctName;
                                best.ModifiedIso = wt.ToString("o");
                                string syn = Path.Combine(svDir, "Syndicator.lua");
                                best.SyndicatorPath = File.Exists(syn) ? syn : null;
                            }
                        }
                    }
                }
                catch { }
            }

            return best;
        }

        private static string EscapeJson(string s)
        {
            if (string.IsNullOrEmpty(s)) return "";
            return s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "").Replace("\n", "");
        }
    }
}
