# PCA (3 axes) on the full panel, then training set = country-years that have a lambda
# VIX is NOT in the PCA: it is carried as is, next to PC1-PC3.
#
# Files needed in the working directory:
#   Donnees_completes1.xlsx  sheet "Donnees": Country, Year, 9 macro variables, VIX (annuel)
#   lambda_panel.xlsx        sheet "Panel":   Country, Year, lambda
# Outputs:
#   pc_scores_all.csv        Country, Year, PC1-PC3, VIX for all country-years (for prediction)
#   training_data_PC.csv     Year, PC1-PC3, VIX, lambda, log_lambda (no country)
#   pca_var_dim12/13/23.png  2D correlation circles
#   pca_3d_variables.html    interactive 3D plot of the 9 variables on Dim 1-3
#
# install.packages(c("readxl", "FactoMineR", "factoextra", "plotly", "htmlwidgets"))

rm(list = ls())
library(readxl); library(FactoMineR); library(factoextra)

data_file   <- "Donnees_completes1.xlsx"
lambda_file <- "lambda_panel.xlsx"

# 1. Full panel ---------------------------------------------------------------
full <- as.data.frame(read_excel(data_file, sheet = "Donnees"))
full <- full[!is.na(full$Year), ]
full$Year <- as.integer(full$Year)

vars <- c("Public debt (% of GDP)", "Inflation (avg consumer prices, annual %)",
          "Real GDP growth (annual %)", "Current account balance (% of GDP)",
          "Government effectiveness", "Political stability", "Rule of law",
          "Non-performing loans rate", "Total reserves (months of imports)")
X <- as.data.frame(lapply(full[, vars], function(v) as.numeric(as.character(v))))
names(X) <- c("Debt","Inflation","GDPgrowth","CurrAcc","GovEff",
              "PolStab","RuleLaw","NPL","Reserves")
VIX <- as.numeric(full[["VIX (annuel)"]])

stopifnot(ncol(X) == 9, !anyNA(X), !anyNA(VIX))
cat("Panel:", nrow(X), "country-years,", length(unique(full$Country)), "countries\n")

# 2. Normalized PCA on the 9 macro variables only -----------------------------
res <- FactoMineR::PCA(X, scale.unit = TRUE, ncp = 3, graph = FALSE)
print(round(res$eig[seq_len(min(5, nrow(res$eig))), , drop = FALSE], 3))
print(round(res$var$coord, 2))           # correlation of each variable with Dim.1-3

n <- nrow(X); p <- ncol(X)
cat("Kaiser keeps:", sum(res$eig[, 1] > 1),
    "| Marchenko-Pastur keeps:", sum(res$eig[, 1] > (1 + sqrt(p / n))^2), "\n")

# 3. Scores of every country-year + VIX as is ---------------------------------
scores <- data.frame(Country = full$Country, Year = full$Year,
                     PC1 = res$ind$coord[, 1], PC2 = res$ind$coord[, 2],
                     PC3 = res$ind$coord[, 3], VIX = VIX)
write.csv(scores, "pc_scores_all.csv", row.names = FALSE)

# 4. Keep only the country-years that have a lambda ---------------------------
lam <- as.data.frame(read_excel(lambda_file, sheet = "Panel"))
lam <- lam[!is.na(lam$lambda), c("Country", "Year", "lambda")]
lam$Year <- as.integer(lam$Year); lam$lambda <- as.numeric(lam$lambda)

train <- merge(scores, lam, by = c("Country", "Year"))
train$log_lambda <- log(train$lambda)
train <- train[order(train$Country, train$Year), ]
print(table(train$Country))              # Egypt 10, Kenya 13, South Africa 16, Uganda 13
cat("Lambda without macro data:", setdiff(unique(lam$Country), unique(full$Country)), "\n")

# 5. Training file without the country column ---------------------------------
write.csv(train[, c("Year", "PC1", "PC2", "PC3", "VIX", "lambda", "log_lambda")],
          "training_data_PC.csv", row.names = FALSE)

# 6. First fit -----------------------------------------------------------------
fit <- lm(log_lambda ~ PC1 + PC2 + PC3 + VIX, data = train)
print(summary(fit))

# 7. Plots (all at the end) ===================================================

# 7a. Scree plot and the three 2D correlation circles (VIX not in the PCA)
print(fviz_eig(res, addlabels = TRUE))

planes <- list(c(1, 2), c(1, 3), c(2, 3))
for (ax in planes) {
  g <- fviz_pca_var(res, axes = ax, col.var = "contrib",
                    gradient.cols = c("#00AFBB", "#E7B800", "#FC4E07"),
                    repel = TRUE) +
       ggplot2::ggtitle(paste0("Variables - Dim ", ax[1], " vs Dim ", ax[2]))
  print(g)
  ggplot2::ggsave(paste0("pca_var_dim", ax[1], ax[2], ".png"), g,
                  width = 7, height = 7, dpi = 150)
}

# 7b. 3D correlation circle (variables on Dim 1-3, VIX not included) ----------
# install.packages(c("plotly", "htmlwidgets"))
library(plotly)

co <- as.data.frame(res$var$coord[, 1:3]); names(co) <- c("D1", "D2", "D3")
co$var <- rownames(co)
# contribution to the 3-axis plane, weighted by each axis's share of variance
co$contrib <- rowSums(res$var$contrib[, 1:3] *
                        matrix(res$eig[1:3, 2], nrow(co), 3, byrow = TRUE)) /
              sum(res$eig[1:3, 2])
pct <- round(res$eig[1:3, 2], 1)

# unit sphere
u <- seq(0, 2 * pi, length.out = 50); v <- seq(0, pi, length.out = 25)
sx <- outer(cos(u), sin(v)); sy <- outer(sin(u), sin(v)); sz <- outer(rep(1, length(u)), cos(v))

p3d <- plot_ly() |>
  add_surface(x = sx, y = sy, z = sz, opacity = 0.08, showscale = FALSE,
              colorscale = list(c(0, 1), c("grey", "grey")), hoverinfo = "skip")

# one segment per variable, origin -> tip
for (i in seq_len(nrow(co))) {
  p3d <- p3d |> add_trace(type = "scatter3d", mode = "lines",
                          x = c(0, co$D1[i]), y = c(0, co$D2[i]), z = c(0, co$D3[i]),
                          line = list(color = "steelblue", width = 5),
                          showlegend = FALSE, hoverinfo = "skip")
}

p3d <- p3d |>
  add_trace(data = co, type = "scatter3d", mode = "markers+text",
            x = ~D1, y = ~D2, z = ~D3, text = ~var, textposition = "top center",
            marker = list(size = 5, color = ~contrib, colorscale = "YlOrRd",
                          showscale = TRUE, colorbar = list(title = "Contrib (%)")),
            showlegend = FALSE) |>
  layout(scene = list(
    xaxis = list(title = paste0("Dim 1 (", pct[1], "%)"), range = c(-1, 1)),
    yaxis = list(title = paste0("Dim 2 (", pct[2], "%)"), range = c(-1, 1)),
    zaxis = list(title = paste0("Dim 3 (", pct[3], "%)"), range = c(-1, 1)),
    aspectmode = "cube"))

print(p3d)                                                     # RStudio Viewer
htmlwidgets::saveWidget(p3d, "pca_3d_variables.html", selfcontained = TRUE)
