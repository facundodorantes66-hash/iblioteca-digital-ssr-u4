from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from database import get_connection

app = FastAPI()
templates = Jinja2Templates(directory="templates")


@app.get("/")
def inicio(request: Request):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM libros ORDER BY id DESC")
    libros = cur.fetchall()

    cur.execute("SELECT * FROM usuarios ORDER BY id DESC")
    usuarios = cur.fetchall()

    cur.execute(
        """
        SELECT p.id, p.fecha_prestamo, p.estado, p.libro_id,
               l.titulo AS libro, u.nombre AS usuario
        FROM prestamos p
        JOIN libros l ON p.libro_id = l.id
        JOIN usuarios u ON p.usuario_id = u.id
        ORDER BY p.id DESC
        """
    )
    prestamos = cur.fetchall()

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "libros": libros,
            "usuarios": usuarios,
            "prestamos": prestamos,
        },
    )


@app.post("/libros/crear")
def crear_libro(
    titulo: str = Form(...),
    autor: str = Form(...),
    categoria: str = Form(...),
    stock: int = Form(...),
):
    limpio_titulo = titulo.strip()
    limpio_autor = autor.strip()
    limpio_categoria = categoria.strip()
    if not limpio_titulo or not limpio_autor or not limpio_categoria or stock < 0:
        return RedirectResponse(url="/", status_code=303)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO libros (titulo, autor, categoria, stock) VALUES (%s, %s, %s, %s)",
        (limpio_titulo, limpio_autor, limpio_categoria, stock),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.get("/libros/editar/{libro_id}")
def editar_libro_vista(request: Request, libro_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM libros WHERE id = %s", (libro_id,))
    libro = cur.fetchone()
    cur.close()
    conn.close()

    if not libro:
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="edit_book.html",
        context={"libro": libro},
    )


@app.post("/libros/editar/{libro_id}")
def actualizar_libro(
    libro_id: int,
    titulo: str = Form(...),
    autor: str = Form(...),
    categoria: str = Form(...),
    stock: int = Form(...),
):
    limpio_titulo = titulo.strip()
    limpio_autor = autor.strip()
    limpio_categoria = categoria.strip()
    if not limpio_titulo or not limpio_autor or not limpio_categoria or stock < 0:
        return RedirectResponse(url="/", status_code=303)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE libros
        SET titulo = %s, autor = %s, categoria = %s, stock = %s
        WHERE id = %s
        """,
        (limpio_titulo, limpio_autor, limpio_categoria, stock, libro_id),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/libros/eliminar/{libro_id}")
def eliminar_libro(libro_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM libros WHERE id = %s", (libro_id,))
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/usuarios/crear")
def crear_usuario(nombre: str = Form(...), correo: str = Form(...)):
    limpio_nombre = nombre.strip()
    limpio_correo = correo.strip().lower()
    if not limpio_nombre or not limpio_correo:
        return RedirectResponse(url="/", status_code=303)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO usuarios (nombre, correo) VALUES (%s, %s) ON CONFLICT (correo) DO NOTHING",
        (limpio_nombre, limpio_correo),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.get("/usuarios/editar/{usuario_id}")
def editar_usuario_vista(request: Request, usuario_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM usuarios WHERE id = %s", (usuario_id,))
    usuario = cur.fetchone()
    cur.close()
    conn.close()

    if not usuario:
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="edit_user.html",
        context={"usuario": usuario},
    )


@app.post("/usuarios/editar/{usuario_id}")
def actualizar_usuario(
    usuario_id: int,
    nombre: str = Form(...),
    correo: str = Form(...),
):
    limpio_nombre = nombre.strip()
    limpio_correo = correo.strip().lower()
    if not limpio_nombre or not limpio_correo:
        return RedirectResponse(url="/", status_code=303)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE usuarios
        SET nombre = %s, correo = %s
        WHERE id = %s
        """,
        (limpio_nombre, limpio_correo, usuario_id),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/usuarios/eliminar/{usuario_id}")
def eliminar_usuario(usuario_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE libros l
        SET stock = stock + sub.total_prestados
        FROM (
            SELECT libro_id, COUNT(*) AS total_prestados
            FROM prestamos
            WHERE usuario_id = %s AND estado = 'Prestado'
            GROUP BY libro_id
        ) AS sub
        WHERE l.id = sub.libro_id
        """,
        (usuario_id,),
    )
    cur.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/prestamos/crear")
def crear_prestamo(libro_id: int = Form(...), usuario_id: int = Form(...)):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT stock FROM libros WHERE id = %s", (libro_id,))
    libro = cur.fetchone()

    cur.execute("SELECT id FROM usuarios WHERE id = %s", (usuario_id,))
    usuario = cur.fetchone()

    if libro and usuario and libro["stock"] > 0:
        cur.execute(
            "INSERT INTO prestamos (libro_id, usuario_id, estado) VALUES (%s, %s, 'Prestado')",
            (libro_id, usuario_id),
        )
        cur.execute(
            "UPDATE libros SET stock = stock - 1 WHERE id = %s",
            (libro_id,),
        )
        conn.commit()

    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/prestamos/devolver/{prestamo_id}")
def devolver_prestamo(prestamo_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT libro_id, estado FROM prestamos WHERE id = %s", (prestamo_id,))
    prestamo = cur.fetchone()

    if prestamo and prestamo["estado"] == "Prestado":
        cur.execute(
            "UPDATE prestamos SET estado = 'Devuelto' WHERE id = %s",
            (prestamo_id,),
        )
        cur.execute(
            "UPDATE libros SET stock = stock + 1 WHERE id = %s",
            (prestamo["libro_id"],),
        )
        conn.commit()

    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/prestamos/eliminar/{prestamo_id}")
def eliminar_prestamo(prestamo_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT libro_id, estado FROM prestamos WHERE id = %s", (prestamo_id,))
    prestamo = cur.fetchone()

    if prestamo:
        if prestamo["estado"] == "Prestado":
            cur.execute(
                "UPDATE libros SET stock = stock + 1 WHERE id = %s",
                (prestamo["libro_id"],),
            )
        cur.execute("DELETE FROM prestamos WHERE id = %s", (prestamo_id,))
        conn.commit()

    cur.close()
    conn.close()
    return RedirectResponse(url="/", status_code=303)