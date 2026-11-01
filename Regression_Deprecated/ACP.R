library(FactoMineR); library(factoextra)

df <- read.csv("data.csv", fileEncoding = "UTF-8-BOM", check.names = FALSE)
# shorter names make the plots readable
names(df) <- c("Debt","Inflation","GDPgrowth","CurrAcc","GovEff",
               "PolStab","RuleLaw","NPL","Reserves")

str(df); summary(df); colSums(is.na(df))
round(cor(df), 2)

# Normalized PCA (centered and scaled)
res <- PCA(df, scale.unit = TRUE, ncp = 9, graph = FALSE)

# Eigenvalues and scree plot
res$eig

fviz_eig(res, addlabels = TRUE)


# Number of axes: Kaiser vs Marchenko-Pastur
n <- nrow(df); p <- ncol(df); q <- p / n
lambda_plus <- (1 + sqrt(q))^2
ev <- res$eig[, 1]
which(ev > 1)            # Kaiser
which(ev > lambda_plus)  # Marchenko-Pastur

# install.packages("plotly")
library(plotly)

co  <- as.data.frame(res$var$coord[, 1:3]); names(co) <- c("D1","D2","D3")
co$var     <- rownames(co)
co$contrib <- rowSums(res$var$contrib[, 1:3] * matrix(res$eig[1:3, 2], nrow(co), 3, byrow = TRUE)) / sum(res$eig[1:3, 2])
ev <- round(res$eig[1:3, 2], 1)

# unit sphere (wireframe-like, transparent)
u <- seq(0, 2*pi, length.out = 50); v <- seq(0, pi, length.out = 25)
sx <- outer(cos(u), sin(v)); sy <- outer(sin(u), sin(v)); sz <- outer(rep(1, length(u)), cos(v))

p <- plot_ly() |>
  add_surface(x = sx, y = sy, z = sz, opacity = 0.08, showscale = FALSE,
              colorscale = list(c(0, 1), c("grey", "grey")), hoverinfo = "skip")

# one segment per variable, origin -> tip
for (i in seq_len(nrow(co))) {
  p <- p |> add_trace(type = "scatter3d", mode = "lines",
                      x = c(0, co$D1[i]), y = c(0, co$D2[i]), z = c(0, co$D3[i]),
                      line = list(color = "steelblue", width = 5),
                      showlegend = FALSE, hoverinfo = "skip")
}

p |>
  add_trace(data = co, type = "scatter3d", mode = "markers+text",
            x = ~D1, y = ~D2, z = ~D3, text = ~var, textposition = "top center",
            marker = list(size = 5, color = ~contrib, colorscale = "YlOrRd",
                          showscale = TRUE, colorbar = list(title = "Contrib (%)")),
            showlegend = FALSE) |>
  layout(scene = list(
    xaxis = list(title = paste0("Dim 1 (", ev[1], "%)"), range = c(-1, 1)),
    yaxis = list(title = paste0("Dim 2 (", ev[2], "%)"), range = c(-1, 1)),
    zaxis = list(title = paste0("Dim 3 (", ev[3], "%)"), range = c(-1, 1)),
    aspectmode = "cube"))

cor(df["GovEff"],df["RuleLaw"])




