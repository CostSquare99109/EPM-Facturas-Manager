from pathlib import Path

from PIL import Image, ImageDraw

LADO = 1024
TAMANOS_ICO = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def crear_imagen():
    imagen = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(imagen)
    for y in range(LADO):
        proporcion = y / (LADO - 1)
        rojo = round(18 + (8 - 18) * proporcion)
        verde = round(58 + (31 - 58) * proporcion)
        azul = round(102 + (56 - 102) * proporcion)
        dibujo.line([(0, y), (LADO, y)], fill=(rojo, verde, azul, 255))
    mascara = Image.new("L", (LADO, LADO), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((10, 10, LADO - 10, LADO - 10), radius=210, fill=255)
    imagen.putalpha(mascara)

    dibujo = ImageDraw.Draw(imagen)
    dibujo.rounded_rectangle((14, 14, LADO - 14, LADO - 14), radius=206, outline=(38, 96, 156, 255), width=18)

    hoja = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    dibujo_hoja = ImageDraw.Draw(hoja)
    izquierda, arriba, derecha, abajo = 236, 170, 760, 850
    pliegue = 150
    dibujo_hoja.rounded_rectangle(
        (izquierda, arriba, derecha, abajo), radius=44, fill=(248, 251, 255, 255)
    )
    dibujo_hoja.polygon(
        [(derecha - pliegue, arriba), (derecha, arriba + pliegue), (derecha - pliegue, arriba + pliegue)],
        fill=(199, 219, 240, 255),
    )
    for indice, ancho in enumerate((430, 360, 400, 300, 380)):
        y = arriba + 250 + indice * 78
        dibujo_hoja.rounded_rectangle((izquierda + 70, y, izquierda + 70 + ancho, y + 26), radius=13, fill=(64, 112, 166, 255))
    dibujo_hoja.rounded_rectangle((izquierda + 70, arriba + 250, izquierda + 300, arriba + 292), radius=16, fill=(24, 88, 160, 255))
    sombra = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle(
        (izquierda + 18, arriba + 20, derecha + 18, abajo + 20), radius=44, fill=(4, 14, 28, 110)
    )
    imagen.alpha_composite(sombra)
    imagen.alpha_composite(hoja)

    centro = (700, 716)
    radio = 190
    dibujo = ImageDraw.Draw(imagen)
    dibujo.ellipse(
        (centro[0] - radio - 21, centro[1] - radio - 21, centro[0] + radio + 21, centro[1] + radio + 21),
        fill=(11, 31, 56, 255),
    )
    dibujo.ellipse(
        (centro[0] - radio, centro[1] - radio, centro[0] + radio, centro[1] + radio),
        fill=(30, 142, 74, 255),
    )
    dibujo.line(
        [
            (centro[0] - 95, centro[1] + 5),
            (centro[0] - 28, centro[1] + 72),
            (centro[0] + 102, centro[1] - 66),
        ],
        fill=(255, 255, 255, 255),
        width=48,
        joint="curve",
    )
    return imagen.resize((256, 256), Image.Resampling.LANCZOS)


def main():
    raiz = Path(__file__).resolve().parents[1]
    destino = raiz / "assets" / "icono.ico"
    destino.parent.mkdir(parents=True, exist_ok=True)
    imagen = crear_imagen()
    imagen.save(destino, format="ICO", sizes=TAMANOS_ICO)
    imagen.save(raiz / "assets" / "icono.png", format="PNG")
    print(f"Icono generado: {destino}")


if __name__ == "__main__":
    main()
