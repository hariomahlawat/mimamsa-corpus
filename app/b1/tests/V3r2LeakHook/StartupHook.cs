// TEST-ONLY positive control (V3A-16 calibration C2). Retains a known amount of native memory per lifecycle switch so
// the harness can measure how well its metrics detect native retention. Reads MIMAMSA_V3R2_LEAKCTL (switch number k
// written by the harness), allocates with NativeMemory.Alloc until it holds k x MIMAMSA_V3R2_LEAK_KIB KiB in blocks of
// MIMAMSA_V3R2_LEAK_BLOCK_KIB KiB, writes every byte (so the pages are committed and touched), then writes k to
// LEAKCTL.ack. Memory is never freed. Does nothing when the variables are absent.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Threading;
using System.Runtime.InteropServices;

internal static class StartupHook
{
    static readonly List<IntPtr> Held = new();

    public static void Initialize()
    {
        string? ctl = Environment.GetEnvironmentVariable("MIMAMSA_V3R2_LEAKCTL");
        if (string.IsNullOrEmpty(ctl)) return;
        long kib = long.Parse(Environment.GetEnvironmentVariable("MIMAMSA_V3R2_LEAK_KIB") ?? "0", CultureInfo.InvariantCulture);
        long block = long.Parse(Environment.GetEnvironmentVariable("MIMAMSA_V3R2_LEAK_BLOCK_KIB") ?? "64", CultureInfo.InvariantCulture) * 1024;
        if (kib <= 0 || block <= 0) return;
        var t = new Thread(() => Loop(ctl, kib * 1024, block)) { IsBackground = true, Name = "v3r2-test-leak" };
        t.Start();
    }

    static unsafe void Loop(string ctl, long bytesPerStep, long block)
    {
        long held = 0; int done = 0;
        while (true)
        {
            int k = done;
            try
            {
                if (File.Exists(ctl))
                {
                    // delete sharing, so the harness can replace the control file while it is being read
                    using var f = new FileStream(ctl, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                    k = int.Parse(new StreamReader(f).ReadToEnd().Trim(), CultureInfo.InvariantCulture);
                }
            }
            catch (IOException) { } catch (FormatException) { } catch (UnauthorizedAccessException) { }
            if (k > done)
            {
                long target = k * bytesPerStep;
                while (held < target)
                {
                    long n = Math.Min(block, target - held);
                    void* p = NativeMemory.Alloc((nuint)n);
                    NativeMemory.Fill(p, (nuint)n, 0xA5);
                    Held.Add((IntPtr)p); held += n;
                }
                done = k;
                // the harness may be reading the ack file at this moment (calibration run c2leak512_n60_r1 crashed here
                // with UnauthorizedAccessException): retry, and never let an exception end the process
                for (int a = 0; a < 200; a++)
                {
                    try
                    {
                        File.WriteAllText(ctl + ".ack.tmp", k.ToString(CultureInfo.InvariantCulture));
                        File.Move(ctl + ".ack.tmp", ctl + ".ack", overwrite: true);
                        break;
                    }
                    catch (IOException) { Thread.Sleep(10); }
                    catch (UnauthorizedAccessException) { Thread.Sleep(10); }
                }
            }
            Thread.Sleep(20);
        }
    }
}
