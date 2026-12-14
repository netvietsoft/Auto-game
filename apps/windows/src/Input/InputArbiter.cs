using System;
using System.Threading;
using System.Threading.Tasks;

namespace NextAI.GamingAgent.Windows.Input
{
    /// <summary>
    /// InputArbiter - Serializes mouse and keyboard inputs across multiple concurrent game agents
    /// Bộ điều phối nhập liệu: Đảm bảo các Agent không tranh chấp chuột/phím vật lý trên desktop
    /// 
    /// Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 14
    /// </summary>
    public class InputArbiter
    {
        private static readonly SemaphoreSlim _lock = new SemaphoreSlim(1, 1);

        public static async Task ExecuteExclusiveActionAsync(Func<Task> action, int timeoutMs = 5000)
        {
            bool acquired = await _lock.WaitAsync(timeoutMs);
            if (!acquired)
            {
                throw new TimeoutException("Input Arbiter lock acquisition timed out");
            }

            try
            {
                await action();
            }
            finally
            {
                _lock.Release();
            }
        }
    }
}
