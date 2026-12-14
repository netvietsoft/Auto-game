package main

import (
	"database/sql"
	"fmt"
	"log"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
	_ "github.com/mattn/go-sqlite3"
)

type DeviceSyncPayload struct {
	DeviceID   string `json:"deviceId" binding:"required"`
	DeviceName string `json:"deviceName"`
	Platform   string `json:"platform" binding:"required"`
	AppVersion string `json:"appVersion"`
}

type RemoteConfigResponse struct {
	Success    bool                   `json:"success"`
	ServerTime string                 `json:"serverTime"`
	Flags      map[string]interface{} `json:"flags"`
}

func main() {
	port := "6000"
	db, err := sql.Open("sqlite3", "./nextai_control_plane.db")
	if err != nil {
		log.Fatalf("Failed to open SQLite database: %v", err)
	}
	defer db.Close()

	r := gin.Default()

	// CORS Middleware
	r.Use(func(c *gin.Context) {
		c.Writer.Header().Set("Access-Control-Allow-Origin", "*")
		c.Writer.Header().Set("Access-Control-Allow-Methods", "POST, GET, OPTIONS, PUT, DELETE")
		c.Writer.Header().Set("Access-Control-Allow-Headers", "Accept, Content-Type, Content-Length, Accept-Encoding, X-CSRF-Token, Authorization")
		if c.Request.Method == "OPTIONS" {
			c.AbortWithStatus(204)
			return
		}
		c.Next()
	})

	api := r.Group("/api/v1")
	{
		// Health check
		api.GET("/health", func(c *gin.Context) {
			c.JSON(http.StatusOK, gin.H{
				"status":    "online",
				"engine":    "Golang High-Performance Core",
				"port":      6000,
				"timestamp": time.Now().UTC().Format(time.RFC3339),
			})
		})

		// Device Sync
		api.POST("/auth/sync-device", func(c *gin.Context) {
			var payload DeviceSyncPayload
			if err := c.ShouldBindJSON(&payload); err != nil {
				c.JSON(http.StatusBadRequest, gin.H{"success": false, "message": err.Error()})
				return
			}

			c.JSON(http.StatusOK, gin.H{
				"success": true,
				"message": "Device synchronized with Golang backend",
				"entitlements": gin.H{
					"isPremium":          true,
					"tier":               "vip_gaming",
					"dailyVlmQuota":      2000,
					"remainingVlmCalls": 1995,
				},
			})
		})

		// Remote Flags
		api.GET("/config/remote-flags", func(c *gin.Context) {
			flags := map[string]interface{}{
				"paid_premium_upgrade":         true,
				"ai_vlm_engine_enabled":        true,
				"admob_app_id":                 "ca-app-pub-4943962635955627~8785461973",
				"admob_interstitial_enabled":   false,
				"anti_cheat_jitter_default_px": 8,
			}

			c.JSON(http.StatusOK, RemoteConfigResponse{
				Success:    true,
				ServerTime: time.Now().UTC().Format(time.RFC3339),
				Flags:      flags,
			})
		})
	}

	fmt.Printf("=======================================================\n")
	fmt.Printf("🚀 NextAI Golang Backend Engine running on Port %s\n", port)
	fmt.Printf("=======================================================\n")

	if err := r.Run(":" + port); err != nil {
		log.Fatalf("Server failed to run: %v", err)
	}
}
