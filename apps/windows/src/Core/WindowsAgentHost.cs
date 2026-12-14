using System;
using System.Threading;
using System.Threading.Tasks;
using NextAI.GamingAgent.Windows.Guard;
using NextAI.GamingAgent.Windows.Input;

namespace NextAI.GamingAgent.Windows.Core
{
    /// <summary>
    /// WindowsAgentHost - Primary host controller for PC Gaming & Emulator automation
    /// Bộ máy thực thi Agent trên Windows và Giả lập Android
    /// 
    /// Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 13
    /// </summary>
    public class WindowsAgentHost
    {
        public string AgentId { get; }
        public string TargetGameExe { get; }
        public bool IsRunning { get; private set; }

        private readonly FocusGuard _focusGuard;

        public WindowsAgentHost(string agentId, string targetGameExe)
        {
            AgentId = agentId;
            TargetGameExe = targetGameExe;
            _focusGuard = new FocusGuard(targetGameExe);
        }

        public async Task StartAsync(CancellationToken cancellationToken)
        {
            IsRunning = true;
            Console.WriteLine($"[NextAI Windows Host] Agent {AgentId} started for target: {TargetGameExe}");

            while (IsRunning && !cancellationToken.IsCancellationRequested)
            {
                if (!_focusGuard.IsTargetInForeground())
                {
                    Console.WriteLine($"[NextAI Windows Host] Focus lost for {TargetGameExe}. Pausing action loop...");
                    await Task.Delay(1000, cancellationToken);
                    continue;
                }

                // Execute action cycle with exclusive input arbiter
                await InputArbiter.ExecuteExclusiveActionAsync(async () =>
                {
                    // Simulated observe -> perceive -> action cycle
                    await Task.Delay(50, cancellationToken);
                });

                await Task.Delay(200, cancellationToken);
            }
        }

        public void Stop()
        {
            IsRunning = false;
            Console.WriteLine($"[NextAI Windows Host] Agent {AgentId} stopped.");
        }
    }
}
