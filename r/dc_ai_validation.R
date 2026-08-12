# DC AI - R validation helper
# 역할: Python 학습 결과(JSON)를 읽어 calibration/성능 요약을 점검

library(jsonlite)

read_report <- function(path = "reports/model_report.json") {
  if (!file.exists(path)) {
    stop("model_report.json not found. Run training first.")
  }
  fromJSON(path)
}

print_summary <- function(report) {
  cat("Best model:", report$best_model, "\n")
  cat("MAE:", report$best_model_metrics$mae, "\n")
  cat("RMSE:", report$best_model_metrics$rmse, "\n")
  cat("R2:", report$best_model_metrics$r2, "\n")
  cat("Recall(high-risk):", report$classification_metrics$recall, "\n")
  cat("False Negative:", report$classification_metrics$false_negative, "\n")
  cat("Brier score:", report$calibration$brier_score, "\n")
}

plot_calibration <- function(report) {
  x <- unlist(report$calibration$curve$mean_predicted_prob)
  y <- unlist(report$calibration$curve$fraction_of_positives)

  plot(x, y, type = "b", pch = 19, col = "#0f5c4d",
       xlab = "Mean Predicted Probability",
       ylab = "Fraction of Positives",
       main = "Calibration Curve")
  abline(0, 1, lty = 2, col = "#bf2a2a")
}

report <- read_report()
print_summary(report)
plot_calibration(report)
