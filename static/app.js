/* SIPANTAS - JavaScript sendiri, tanpa pustaka luar. */
(function () {
  "use strict";

  /* ---------------- tab ---------------- */
  /* Satu bilah tab per halaman. Peran ARIA dipasang di sini supaya penanda di
     web.py tetap ringkas, lengkap dengan panah kiri/kanan dan ingatan per
     halaman. Tab yang memuat sasaran #hash menang atas ingatan itu. */
  function pasangTab() {
    document.querySelectorAll('.tab[role="tablist"]').forEach(function (tab) {
      var tombol = Array.prototype.slice.call(tab.querySelectorAll("button[data-panel]"));
      var panel = tombol.map(function (b) { return document.getElementById(b.dataset.panel); });
      var kunci = "tab-" + (tab.dataset.tab || location.pathname);

      panel.forEach(function (p, i) {
        if (!p) return;
        p.setAttribute("role", "tabpanel");
        p.setAttribute("aria-labelledby", tombol[i].id);
        p.setAttribute("tabindex", "0");
      });

      function pilih(b, fokus) {
        tombol.forEach(function (x, i) {
          var aktif = x === b;
          x.classList.toggle("aktif", aktif);
          x.setAttribute("aria-selected", aktif ? "true" : "false");
          x.tabIndex = aktif ? 0 : -1;
          if (panel[i]) panel[i].classList.toggle("aktif", aktif);
        });
        if (fokus) b.focus();
        try { localStorage.setItem(kunci, b.dataset.panel); } catch (e) {}
      }

      tab.addEventListener("click", function (ev) {
        var b = ev.target.closest("button[data-panel]");
        if (b) pilih(b);
      });

      tab.addEventListener("keydown", function (ev) {
        var i = tombol.indexOf(document.activeElement);
        if (i < 0) return;
        var tujuan = { ArrowRight: i + 1, ArrowLeft: i - 1,
                       Home: 0, End: tombol.length - 1 }[ev.key];
        if (tujuan === undefined) return;
        ev.preventDefault();
        pilih(tombol[(tujuan + tombol.length) % tombol.length], true);
      });

      var awal = null;
      if (location.hash) {
        var sasaran = document.querySelector(location.hash);
        var induk = sasaran && sasaran.closest(".panel");
        if (induk) awal = tab.querySelector('button[data-panel="' + induk.id + '"]');
      }
      if (!awal && !tab.dataset.tahap) {
        /* Bilah langkah selalu mulai dari langkah satu: isian yang belum
           tersimpan hilang saat halaman dimuat ulang, jadi meneruskan ke
           tengah-tengah hanya membingungkan. */
        var simpan = null;
        try { simpan = localStorage.getItem(kunci); } catch (e) {}
        awal = simpan && tab.querySelector('button[data-panel="' + simpan + '"]');
      }
      pilih(awal || tombol[0]);
      if (tab.dataset.tahap) tandaiLangkah(tab);
    });
  }

  /* ---------------- menu samping ---------------- */
  /* Dua keadaan yang tak berkaitan:
       kuncup  - layar lebar, menu menyempit jadi ikon saja. Diingat.
       buka    - layar sempit, menu keluar sebagai laci di atas isi. Tidak
                 diingat: tiap halaman baru mestinya mulai tertutup.
     Keduanya kelas di <html> supaya CSS saja yang mengatur tampilannya. */
  function pasangMenu() {
    var akar = document.documentElement;
    var kuncup = document.getElementById("kuncup");
    var buka = document.getElementById("buka-nav");
    var tabir = document.getElementById("tabir");
    var samping = document.getElementById("samping");

    if (kuncup) {
      var labeli = function () {
        var ada = akar.classList.contains("menu-kuncup");
        var teks = ada ? "Lebarkan menu" : "Kuncupkan menu";
        kuncup.setAttribute("aria-label", teks);
        kuncup.title = teks;
      };
      labeli();
      kuncup.addEventListener("click", function () {
        var ada = akar.classList.toggle("menu-kuncup");
        try { localStorage.setItem("menu-kuncup", ada ? "1" : "0"); } catch (e) {}
        labeli();
      });
    }

    function laci(tampil) {
      akar.classList.toggle("menu-buka", tampil);
      if (buka) buka.setAttribute("aria-expanded", tampil ? "true" : "false");
      if (tabir) tabir.hidden = !tampil;
    }
    if (buka) buka.addEventListener("click", function () {
      laci(!akar.classList.contains("menu-buka"));
    });
    if (tabir) tabir.addEventListener("click", function () { laci(false); });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && akar.classList.contains("menu-buka")) laci(false);
    });
    /* Menekan tautan menu di layar sempit langsung menutup lacinya, jadi
       halaman berikutnya tidak tertutup laci yang masih terbuka. */
    if (samping) samping.addEventListener("click", function (ev) {
      if (ev.target.closest("a")) laci(false);
    });
    /* Bilah atas (layar sempit) diberi bayangan begitu halaman digulung. */
    var atas = document.querySelector(".atas");
    if (atas) {
      var gulung = function () { atas.classList.toggle("melayang", window.scrollY > 4); };
      gulung();
      window.addEventListener("scroll", gulung, { passive: true });
    }
  }

  /* ---------------- langkah pengisian berkas baru ---------------- */
  /* Bilah langkah memakai tombol tab yang sama; yang ditambahkan di sini cuma
     tombol maju/mundur dan penanda langkah yang sudah dilewati. */
  function tandaiLangkah(tab) {
    var tombol = Array.prototype.slice.call(tab.querySelectorAll("button[data-panel]"));
    var kini = tombol.findIndex(function (b) { return b.classList.contains("aktif"); });
    tombol.forEach(function (b, i) {
      b.classList.toggle("lewat", i < kini);
    });
  }

  function pasangLangkah() {
    var tab = document.querySelector(".tab.tahap");
    if (!tab) return;
    var tombol = Array.prototype.slice.call(tab.querySelectorAll("button[data-panel]"));

    function geser(arah) {
      var i = tombol.findIndex(function (b) { return b.classList.contains("aktif"); });
      var tujuan = tombol[i + arah];
      if (!tujuan) return;
      tujuan.click();
      tandaiLangkah(tab);
      /* Ke atas, supaya judul langkah yang baru benar-benar terlihat. */
      var atas = document.querySelector(".lengket-atas");
      window.scrollTo({ top: atas ? atas.offsetTop : 0, behavior: "smooth" });
    }

    document.addEventListener("click", function (ev) {
      if (ev.target.closest("[data-tahap-maju]")) { ev.preventDefault(); geser(1); }
      else if (ev.target.closest("[data-tahap-mundur]")) { ev.preventDefault(); geser(-1); }
    });
    tab.addEventListener("click", function () { setTimeout(function () { tandaiLangkah(tab); }, 0); });
  }

  /* ---------------- baris dinamis ---------------- */
  function nomori(wadah) {
    var i = 1;
    wadah.querySelectorAll(".baris").forEach(function (b) {
      var n = b.querySelector(".nomor") || b.querySelector(".no");
      if (n) n.textContent = i;
      var p = b.querySelector(".pegang");
      if (p) p.setAttribute("aria-label", "Pindahkan baris " + i);
      i++;
    });
  }

  function tetangga(baris, arah) {
    var x = baris[arah];
    while (x && !(x.classList && x.classList.contains("baris"))) x = x[arah];
    return x;
  }

  /* Ubah urutan DOM, lalu baris lain yang ikut tergeser meluncur dari tempat
     lamanya ke tempat barunya (FLIP) — jadi mata bisa mengikuti perpindahannya. */
  function denganAnimasi(wadah, kecuali, ubah) {
    var semua = [].slice.call(wadah.querySelectorAll(".baris"));
    var awal = semua.map(function (b) { return b.getBoundingClientRect().top; });
    ubah();
    semua.forEach(function (b, i) {
      if (b === kecuali) return;
      b.classList.remove("mendarat");
      b.style.transform = "";
      var d = awal[i] - b.getBoundingClientRect().top;
      if (!d) return;
      b.style.transform = "translateY(" + d + "px)";
      void b.offsetWidth;
      b.classList.add("mendarat");
      b.style.transform = "";
    });
  }

  /* Urutan berubah = formulir berubah: peringatan "belum disimpan" ikut tahu. */
  function urutanBerubah(wadah) {
    nomori(wadah);
    wadah.dispatchEvent(new Event("input", { bubbles: true }));
  }

  /* Laju gulir halaman saat menyeret di dekat tepi layar (0 = diam). */
  function lajuGulir(y) {
    var tepiAtas = 90, tepiBawah = window.innerHeight - 70;
    /* Di tab Dokumen bilah "Cocokkan" lengket jauh ke bawah: mulai dari sana. */
    var bilah = document.querySelector(".panel.aktif [data-cek-dok]");
    if (bilah) tepiAtas = Math.max(tepiAtas, Math.min(
      bilah.getBoundingClientRect().bottom + 30, window.innerHeight * 0.6));
    if (y < tepiAtas) return -Math.min(18, (tepiAtas - y) / 4);
    if (y > tepiBawah) return Math.min(18, (y - tepiBawah) / 4);
    return 0;
  }

  /* Memindah dokumen antara slot Dokumen baku, sela-selanya, dan kartu Dokumen
     tambahan. Slot tetap di tempatnya; yang berpindah uraian dan keasliannya.
     Tujuannya salah satu dari:
       { cara: "isi", el: slot }          mengisi slot kosong; slot terisi hanya
                                          dengan tukar: true (menu ⇄)
       { cara: "sisip", sebelum: elemen } jadi baris di antara slot baku
       { cara: "tambahan", sebelum: … }   jadi baris di kartu Dokumen tambahan
     Menyeret tidak pernah menukar isi. Slot rinci (Akta Ikrar Wakaf dan
     sejenisnya) hanya menerima, dan hanya saat masih kosong: nomor, tanggal, dan
     pejabatnya tidak punya tempat di baris biasa. Tempat tiap sisipan dicatat di
     isian tersembunyi dokumen_setelah. Semuanya baru tersimpan waktu Simpan. */
  var pindahDokumen = (function () {
    var bayang = null, tujuan = null, garis = null;

    function wadahBaris() { return document.querySelector('[data-dinamis="dokumen"]'); }
    function semuaSlot() { return [].slice.call(document.querySelectorAll(".panel [data-slot-baku]")); }
    function slot(el) { return el.hasAttribute("data-slot-baku"); }
    function medan(el) {
      var k = el.dataset.slotBaku;
      return slot(el)
        ? { uraian: el.querySelector('[name="baku_' + k + '"]'),
            asli: el.querySelector('[name="baku_asli_' + k + '"]') }
        : { uraian: el.querySelector('[name="dokumen_uraian"]'),
            asli: el.querySelector('[name="dokumen_keaslian"]') };
    }
    function kosong(el) {
      return ![].some.call(el.querySelectorAll("textarea,input:not([type=hidden])"),
        function (x) { return x.value.trim() !== ""; });
    }
    function rinci(el) { return el.classList.contains("rincian"); }
    function label(el) {
      return slot(el) ? el.querySelector("label").textContent.trim() : "Dokumen tambahan & alas hak";
    }
    /* Kartu Dokumen baku: slot dan sisipan bersaudara langsung di badannya. */
    function badanBaku() { return semuaSlot()[0].parentNode; }
    function satuan() {
      return [].filter.call(badanBaku().children, function (n) {
        return slot(n) || n.classList.contains("baris");
      });
    }
    function slotSebelum(el) {
      for (var n = el.previousElementSibling; n; n = n.previousElementSibling)
        if (slot(n)) return n;
      return null;
    }
    function catatTempat() {
      satuan().forEach(function (b) {
        if (slot(b)) return;
        var s = slotSebelum(b);
        b.querySelector('[name="dokumen_setelah"]').value = s ? s.dataset.slotBaku : "awal";
      });
      wadahBaris().querySelectorAll('[name="dokumen_setelah"]').forEach(function (x) {
        x.value = "";
      });
    }
    function boleh(asal, t) {
      if (!t || kosong(asal) || (slot(asal) && rinci(asal))) return false;
      if (t.cara === "tambahan") return asal.parentNode !== wadahBaris();
      if (t.cara === "sisip")            /* di tempatnya sendiri = tidak berpindah */
        return t.sebelum !== asal && asal.nextElementSibling !== t.sebelum;
      return t.el !== asal && (kosong(t.el) || (!!t.tukar && !rinci(t.el)));
    }
    function sebut(t) {
      if (t.cara === "tambahan") return "Pindah ke Dokumen tambahan & alas hak";
      if (t.cara === "isi") return "Isi ke " + label(t.el);
      var s = slotSebelum(t.sebelum);
      return s ? "Sisipkan setelah " + label(s) : "Sisipkan di paling atas";
    }
    function baca(el) { var m = medan(el); return { uraian: m.uraian.value, asli: m.asli.value }; }
    function tulis(el, isi) {
      var m = medan(el);
      if (![].some.call(m.asli.options, function (o) { return o.value === isi.asli; }))
        m.asli.add(new Option(isi.asli, isi.asli));
      m.uraian.value = isi.uraian;
      m.asli.value = isi.asli;
      m.uraian.dispatchEvent(new Event("input", { bubbles: true }));
      m.asli.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function kedip(el) {
      el.classList.remove("dipindah");
      void el.offsetWidth;
      el.classList.add("dipindah");
    }

    /* Kembalikan elemen tempat dokumennya sekarang berada, atau null bila ditolak. */
    function pindah(asal, t) {
      if (!boleh(asal, t)) return null;
      var w = wadahBaris(), jadi;
      if (t.cara === "isi") {
        var isi = baca(asal), lama = baca(t.el), tukar = !kosong(t.el);
        jadi = t.el;
        tulis(jadi, isi);
        if (tukar || slot(asal)) {
          tulis(asal, tukar ? lama : { uraian: "", asli: "" });
          /* Dokumen dari slot baku bukan alas hak walau menempati barisnya. */
          var kat = asal.querySelector('[name="dokumen_kategori"]');
          if (kat) kat.value = "tambahan";
          if (tukar) kedip(asal);
        } else asal.remove();
      } else {
        var induk = t.cara === "sisip" ? badanBaku() : w;
        jadi = asal;
        if (slot(asal))
          jadi = document.importNode(w.querySelector("template").content, true).querySelector(".baris");
        jadi.classList.remove("mendarat");
        induk.insertBefore(jadi, t.sebelum && t.sebelum.parentNode === induk ? t.sebelum : null);
        if (slot(asal)) {
          tulis(jadi, baca(asal));
          tulis(asal, { uraian: "", asli: "" });
        }
      }
      catatTempat();
      urutanBerubah(w);
      kedip(jadi);
      /* Saringan "Cocokkan dengan dokumen fisik" dihitung ulang bila terpakai. */
      var cari = document.querySelector("[data-cek-dok-cari]");
      if (cari && cari.value) cari.dispatchEvent(new Event("input", { bubbles: true }));
      return jadi;
    }

    function hapusSorot() {
      if (tujuan && tujuan.cara === "isi") tujuan.el.classList.remove("tujuan-seret");
      wadahBaris().classList.remove("tujuan-seret");
      var b = wadahBaris().querySelector(".sisip-sebelum");
      if (b) b.classList.remove("sisip-sebelum");
      if (garis) garis.remove();
      garis = tujuan = null;
    }
    /* Elemen teratas di bawah kursor yang menentukan, jadi slot yang tertutup
       bilah lengket di atas halaman tidak ikut jadi tujuan. */
    function cariTujuan(asal, x, y) {
      var el = document.elementsFromPoint(x, y).filter(function (n) { return !asal.contains(n); })[0];
      if (!el) return null;
      var badan = badanBaku(), t = null, r;
      if (badan.contains(el)) {
        var u = satuan().filter(function (n) { return n.offsetParent !== null; });
        var kena = u.filter(function (n) { return n !== asal && n.contains(el); })[0];
        if (kena && slot(kena) && kosong(kena)) {
          /* Slot kosong: tengahnya diisi, tepinya untuk menyisipkan. */
          r = kena.getBoundingClientRect();
          var tepi = Math.min(16, r.height * 0.2);
          if (y > r.top + tepi && y < r.bottom - tepi) {
            t = { cara: "isi", el: kena };
            return boleh(asal, t) ? t : null;
          }
        }
        var bawah = u.filter(function (n) {
          var q = n.getBoundingClientRect();
          return y < q.top + q.height / 2;
        })[0];
        var akhir = u[u.length - 1];
        if (bawah) {
          r = bawah.getBoundingClientRect();
          t = { cara: "sisip", sebelum: bawah, y: r.top };
        } else if (akhir) {
          r = akhir.getBoundingClientRect();
          /* Di bawah slot terakhir tinggal dua kalimat telaah, bukan tujuan. */
          if (y > r.bottom + 12) return null;
          t = { cara: "sisip", sebelum: akhir.nextElementSibling, y: r.bottom };
        } else return null;
        t.kiri = r.left;
        t.lebar = r.width;
      } else if (el.closest('[data-salin-kartu="dokumen"]')) {
        t = { cara: "tambahan", sebelum: [].filter.call(wadahBaris().querySelectorAll(".baris"),
          function (b) {
            var q = b.getBoundingClientRect();
            return y < q.top + q.height / 2;
          })[0] || null };
      }
      return boleh(asal, t) ? t : null;
    }
    function gerak(asal, x, y) {
      hapusSorot();
      var t = tujuan = cariTujuan(asal, x, y);
      if (t && t.cara === "isi") t.el.classList.add("tujuan-seret");
      if (t && t.cara === "tambahan") {
        wadahBaris().classList.add("tujuan-seret");
        if (t.sebelum) t.sebelum.classList.add("sisip-sebelum");
      }
      if (t && t.cara === "sisip") {
        garis = document.createElement("div");
        garis.className = "garis-sisip";
        garis.style.left = t.kiri + "px";
        garis.style.width = t.lebar + "px";
        garis.style.top = (t.y - 2) + "px";
        document.body.appendChild(garis);
      }
      /* Baris Dokumen tambahan sudah ikut kursor di daftarnya sendiri. */
      if (!t && asal.parentNode === wadahBaris()) {
        if (bayang) { bayang.remove(); bayang = null; }
        return;
      }
      if (!bayang) {
        bayang = document.createElement("div");
        bayang.className = "bayang-seret";
        document.body.appendChild(bayang);
      }
      var teks = baca(asal).uraian.trim();
      bayang.textContent = t ? sebut(t) : teks.length > 60 ? teks.slice(0, 60) + "…" : teks;
      bayang.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - bayang.offsetWidth - 8)) + "px";
      bayang.style.top = (y + 16) + "px";
    }
    /* Akhiri seretan; kembalikan tujuannya (null = tidak di atas tujuan). */
    function lepas() {
      var t = tujuan;
      hapusSorot();
      if (bayang) { bayang.remove(); bayang = null; }
      return t;
    }

    /* ---- menyeret slot dan sisipan di kartu Dokumen baku ---- */
    function pasangSeretSlot(kartu) {
      var a = null;
      function gulir() {
        if (!a) return;
        var v = a.mulai ? lajuGulir(a.y) : 0;
        if (v) { window.scrollBy(0, v); gerak(a.el, a.x, a.y); }
        a.raf = requestAnimationFrame(gulir);
      }
      kartu.addEventListener("pointerdown", function (ev) {
        var p = ev.target.closest(".pegang");
        if (!p || a || p.disabled || (ev.pointerType === "mouse" && ev.button !== 0)) return;
        var el = p.closest("[data-slot-baku],.baris");
        if (!el || el.parentNode !== badanBaku() || kosong(el)) return;
        ev.preventDefault();
        try { p.setPointerCapture(ev.pointerId); } catch (e) {}
        a = { el: el, id: ev.pointerId, x0: ev.clientX, y0: ev.clientY,
              x: ev.clientX, y: ev.clientY, mulai: false };
        a.raf = requestAnimationFrame(gulir);
      });
      document.addEventListener("pointermove", function (ev) {
        if (!a || ev.pointerId !== a.id) return;
        a.x = ev.clientX;
        a.y = ev.clientY;
        if (!a.mulai) {
          if (Math.abs(a.x - a.x0) + Math.abs(a.y - a.y0) < 5) return;
          a.mulai = true;
          a.el.classList.add("diangkat");
          document.body.classList.add("menyeret-dokumen");
        }
        gerak(a.el, a.x, a.y);
      });
      function selesai(ev) {
        if (!a || ev.pointerId !== a.id) return;
        var s = a;
        a = null;
        cancelAnimationFrame(s.raf);
        s.el.classList.remove("diangkat");
        document.body.classList.remove("menyeret-dokumen");
        var t = lepas();
        if (t && s.mulai && ev.type === "pointerup") pindah(s.el, t);
      }
      document.addEventListener("pointerup", selesai);
      document.addEventListener("pointercancel", selesai);
    }

    /* ---- tombol ⇄: menu tujuan ---- */
    var menu = null, pemicu = null;
    function tutup(fokus) {
      if (!menu) return;
      menu.remove();
      menu = null;
      pemicu.setAttribute("aria-expanded", "false");
      if (fokus) pemicu.focus();
    }
    /* Menempel pada tombolnya, juga selagi halaman masih bergulir. */
    function letak() {
      var r = pemicu.getBoundingClientRect();
      menu.style.left = Math.max(8, Math.min(r.right - menu.offsetWidth,
        window.innerWidth - menu.offsetWidth - 8)) + "px";
      menu.style.top = Math.max(8, Math.min(r.bottom + 4,
        window.innerHeight - menu.offsetHeight - 8)) + "px";
    }
    function buka(tombol) {
      var asal = tombol.closest("[data-slot-baku],.baris"), w = wadahBaris();
      pemicu = tombol;
      menu = document.createElement("div");
      menu.className = "pindah-menu";
      menu.setAttribute("role", "menu");
      menu.setAttribute("aria-label", "Pindahkan ke");
      var judul = document.createElement("p");
      judul.className = "petunjuk";
      judul.textContent = kosong(asal) ? "Uraiannya masih kosong, belum ada yang dipindahkan."
                                       : "Pindahkan ke…";
      menu.appendChild(judul);
      function butir(teks, t) {
        var b = document.createElement("button");
        b.type = "button";
        b.setAttribute("role", "menuitem");
        b.disabled = !boleh(asal, t);
        b.textContent = teks;
        b.addEventListener("click", function () {
          tutup(false);
          var jadi = pindah(asal, t);
          if (!jadi) return;
          jadi.scrollIntoView({ block: "center", behavior: "smooth" });
          medan(jadi).uraian.focus({ preventScroll: true });
        });
        menu.appendChild(b);
      }
      function kepala(teks) {
        var p = document.createElement("p");
        p.className = "petunjuk";
        p.textContent = teks;
        menu.appendChild(p);
      }
      if (!kosong(asal)) {
        if (asal.parentNode !== w) butir(label(w), { cara: "tambahan", sebelum: null });
        semuaSlot().forEach(function (t) {
          if (t === asal) return;
          var isi = !kosong(t);
          butir(label(t) + (!isi ? "" : rinci(t) ? " (sudah terisi)" : " (terisi, bertukar)"),
                { cara: "isi", el: t, tukar: true });
        });
        kepala("Sisipkan di antara Dokumen baku, tanpa bertukar");
        butir("Paling atas", { cara: "sisip", sebelum: satuan()[0] });
        semuaSlot().forEach(function (t) {
          if (t !== asal) butir("Setelah " + label(t), { cara: "sisip", sebelum: t.nextElementSibling });
        });
      }
      document.body.appendChild(menu);
      letak();
      tombol.setAttribute("aria-expanded", "true");
      var satu = menu.querySelector("button:not(:disabled)");
      if (satu) satu.focus();
    }

    function pasang() {
      var kartu = document.querySelector('.panel [data-salin-kartu="baku"]');
      if (!kartu || !wadahBaris()) return;
      pasangSeretSlot(kartu);
      /* Sisipan: tombol hapus, dan pegangan yang terfokus digeser dengan ↑ / ↓. */
      function sisipan(ev, pilih) {
        var t = ev.target.closest(pilih), b = t && t.closest(".baris");
        return b && b.parentNode === badanBaku() ? b : null;
      }
      kartu.addEventListener("click", function (ev) {
        var b = sisipan(ev, '[data-aksi="hapus"]');
        if (!b) return;
        ev.preventDefault();
        b.remove();
        urutanBerubah(wadahBaris());
      });
      kartu.addEventListener("keydown", function (ev) {
        if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
        var b = sisipan(ev, ".pegang");
        if (!b) return;
        ev.preventDefault();
        var naik = ev.key === "ArrowUp", u = satuan();
        var lain = u[u.indexOf(b) + (naik ? -1 : 1)];
        if (!lain) return;
        lain.parentNode.insertBefore(b, naik ? lain : lain.nextSibling);
        catatTempat();
        urutanBerubah(wadahBaris());
        kedip(b);
        ev.target.closest(".pegang").focus();
      });
      document.addEventListener("click", function (ev) {
        var t = ev.target.closest("[data-pindah-dokumen]");
        if (t) {
          ev.preventDefault();
          var sama = menu && pemicu === t;
          tutup(false);
          if (!sama) buka(t);
        } else if (menu && !menu.contains(ev.target)) tutup(false);
      });
      document.addEventListener("keydown", function (ev) {
        if (!menu) return;
        if (ev.key === "Escape") { ev.preventDefault(); tutup(true); return; }
        if (ev.key === "Tab") { tutup(true); return; }
        if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
        var b = [].slice.call(menu.querySelectorAll("button:not(:disabled)"));
        if (!b.length) return;
        ev.preventDefault();
        var i = b.indexOf(document.activeElement) + (ev.key === "ArrowDown" ? 1 : -1);
        b[(i + b.length) % b.length].focus();
      });
      window.addEventListener("scroll", function (ev) {
        if (menu && ev.target !== menu) letak();
      }, true);
    }

    return { gerak: gerak, lepas: lepas, pindah: pindah, pasang: pasang };
  })();

  /* Seret-lepas lewat pegangan ⠿ di tiap baris. Memakai Pointer Events, jadi
     tetikus, layar sentuh, dan pena sama-sama jalan. Baris ikut kursor dan
     tetangganya menyingkir saat itu juga; urutan tersimpan waktu Simpan,
     sama seperti isian lainnya. Pegangan yang terfokus bisa digeser dengan
     ↑ / ↓ dari papan ketik. */
  function pasangSeret(wadah) {
    var aktif = null;
    /* Baris Dokumen tambahan boleh dilepas di kartu Dokumen baku. */
    var luar = wadah.dataset.dinamis === "dokumen" ? pindahDokumen : null;

    function perbarui() {
      var a = aktif, b = a.baris;
      var dy = a.y + window.scrollY - a.y0;
      var tengah = b.offsetTop + b.offsetHeight / 2 + dy;
      var atas = tetangga(b, "previousElementSibling");
      var bawah = tetangga(b, "nextElementSibling");
      var tukar = null;
      if (atas && tengah < atas.offsetTop + atas.offsetHeight / 2)
        tukar = function () { wadah.insertBefore(b, atas); };
      else if (bawah && tengah > bawah.offsetTop + bawah.offsetHeight / 2)
        tukar = function () { wadah.insertBefore(b, bawah.nextSibling); };
      if (tukar) {
        var sebelum = b.offsetTop;
        denganAnimasi(wadah, b, tukar);
        a.y0 += b.offsetTop - sebelum;
        /* Memindah simpul DOM melepas tangkapan pointer; tangkap lagi. */
        try { a.pegang.setPointerCapture(a.id); } catch (e) {}
        a.berubah = true;
        return perbarui();
      }
      /* Jangan sampai keluar jauh dari daftarnya. */
      var semua = wadah.querySelectorAll(".baris");
      var pertama = semua[0], akhir = semua[semua.length - 1];
      var min = pertama.offsetTop - b.offsetTop - 12;
      var maks = akhir.offsetTop + akhir.offsetHeight - b.offsetTop - b.offsetHeight + 12;
      b.style.transform = "translateY(" + Math.max(min, Math.min(maks, dy)) + "px)";
    }

    /* Kursor di dekat tepi layar: halaman ikut menggulir pelan-pelan. */
    function gulir() {
      if (!aktif) return;
      var v = lajuGulir(aktif.y);
      if (v && aktif.mulai) {
        window.scrollBy(0, v);
        perbarui();
        if (luar) luar.gerak(aktif.baris, aktif.x, aktif.y);
      }
      aktif.raf = requestAnimationFrame(gulir);
    }

    wadah.addEventListener("pointerdown", function (ev) {
      var p = ev.target.closest(".pegang");
      if (!p || aktif || (ev.pointerType === "mouse" && ev.button !== 0)) return;
      var baris = p.closest(".baris");
      if (!baris || baris.parentNode !== wadah) return;
      ev.preventDefault();
      try { p.setPointerCapture(ev.pointerId); } catch (e) {}
      baris.classList.remove("mendarat");
      baris.style.transform = "";
      aktif = { baris: baris, pegang: p, id: ev.pointerId, x: ev.clientX, y: ev.clientY,
                berikut: baris.nextSibling,
                y0: ev.clientY + window.scrollY, mulai: false, berubah: false };
      aktif.raf = requestAnimationFrame(gulir);
    });

    /* Di document: kursor boleh keluar dari daftar ini (ke kartu lain). */
    document.addEventListener("pointermove", function (ev) {
      if (!aktif || ev.pointerId !== aktif.id) return;
      aktif.x = ev.clientX;
      aktif.y = ev.clientY;
      if (!aktif.mulai) {
        if (Math.abs(ev.clientY + window.scrollY - aktif.y0) < 4) return;
        aktif.mulai = true;
        aktif.baris.classList.add("diseret");
        wadah.classList.add("menyeret");
      }
      perbarui();
      if (luar) luar.gerak(aktif.baris, aktif.x, aktif.y);
    });

    function selesai(ev) {
      if (!aktif || ev.pointerId !== aktif.id) return;
      var a = aktif;
      aktif = null;
      cancelAnimationFrame(a.raf);
      wadah.classList.remove("menyeret");
      a.baris.classList.remove("diseret");
      a.baris.classList.add("mendarat");
      a.baris.style.transform = "";
      var tujuan = luar && luar.lepas();
      if (tujuan && a.mulai && ev.type === "pointerup") {
        /* Ke kartu lain: urutan yang sempat berubah di jalan dikembalikan. */
        if (a.berubah) { wadah.insertBefore(a.baris, a.berikut); nomori(wadah); }
        luar.pindah(a.baris, tujuan);
        return;
      }
      if (a.berubah) urutanBerubah(wadah);
    }
    document.addEventListener("pointerup", selesai);
    document.addEventListener("pointercancel", selesai);

    wadah.addEventListener("keydown", function (ev) {
      var p = ev.target.closest && ev.target.closest(".pegang");
      if (!p || (ev.key !== "ArrowUp" && ev.key !== "ArrowDown")) return;
      var baris = p.closest(".baris");
      var lain = tetangga(baris, ev.key === "ArrowUp" ? "previousElementSibling" : "nextElementSibling");
      ev.preventDefault();
      if (!lain) return;
      denganAnimasi(wadah, null, function () {
        wadah.insertBefore(baris, ev.key === "ArrowUp" ? lain : lain.nextSibling);
      });
      p.focus();
      baris.classList.remove("dipindah");
      void baris.offsetWidth;
      baris.classList.add("dipindah");
      urutanBerubah(wadah);
    });
  }

  function pasangBarisDinamis() {
    document.querySelectorAll("[data-dinamis]").forEach(function (wadah) {
      var contoh = wadah.querySelector("template");

      wadah.addEventListener("click", function (ev) {
        var t = ev.target.closest("button");
        if (!t) return;
        var baris = t.closest(".baris");
        if (t.dataset.aksi === "hapus" && baris) {
          ev.preventDefault();
          baris.remove();
          urutanBerubah(wadah);
        }
      });
      pasangSeret(wadah);

      var tambah = document.querySelector('[data-tambah="' + wadah.dataset.dinamis + '"]');
      if (tambah && contoh) {
        tambah.addEventListener("click", function (ev) {
          ev.preventDefault();
          var isi = document.importNode(contoh.content, true);
          wadah.appendChild(isi);
          nomori(wadah);
          var baru = wadah.lastElementChild.querySelector("input,textarea,select");
          if (baru) baru.focus();
        });
      }
      nomori(wadah);
    });
  }

  /* ------------- desa mengikuti kecamatan ------------- */
  function pasangWilayah() {
    var kec = document.getElementById("f_kecamatan");
    var desa = document.getElementById("f_desa");
    if (!kec || !desa || !window.DAFTAR_DESA) return;

    function isi() {
      var terpilih = desa.dataset.terpilih || desa.value;
      var pilihan = window.DAFTAR_DESA.filter(function (d) {
        return !kec.value || String(d.kecamatan_id) === String(kec.value);
      });
      desa.innerHTML = '<option value="">- pilih desa/kelurahan -</option>';
      pilihan.forEach(function (d) {
        var o = document.createElement("option");
        o.value = d.id;
        o.textContent = d.jenis + " " + d.nama + (d.pejabat ? "  (" + d.pejabat + ")" : "");
        if (String(d.id) === String(terpilih)) o.selected = true;
        desa.appendChild(o);
      });
    }
    kec.addEventListener("change", function () { desa.dataset.terpilih = ""; isi(); });
    isi();
  }

  /* ------------- NIB: kode desa terisi sendiri, dan NIB dobel -------------
     NIB 13 angka = kode BPN desa (8) + nomor bidang (5); lihat berkas/nib.py. */
  function pasangNib() {
    var nib = document.getElementById("f_nib"), desa = document.getElementById("f_desa");
    var wadah = document.querySelector("[data-nib-pesan]");
    if (!nib || !desa || !wadah || !window.DAFTAR_DESA) return;
    var otomatis = "", giliran = 0;     // otomatis: isi terakhir yang ditulis di sini

    function angka(s) { return s.replace(/\D/g, ""); }
    function kode() {
      var d = window.DAFTAR_DESA.filter(function (x) { return String(x.id) === desa.value; })[0];
      return d ? d.kode_nib || "" : "";
    }
    function tulis(k, urut) {
      var baru = k.replace(/(..)/g, "$1.") + (urut ? ("0000" + urut).slice(-5) : "");
      otomatis = baru;
      if (nib.value !== baru) {
        nib.value = baru;
        nib.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }

    /* Nomor bidang saja -> NIB lengkap. NIB lengkap dari PBT atau PHPT dan NIB
       elektronik 14 angka tidak disentuh. */
    function lengkapi() {
      var k = kode(), a = angka(nib.value);
      if (!k || !a || /[^\d.\s]/.test(nib.value)) return;
      if (a.length <= 5) tulis(k, a);
      else if (a.indexOf(k) === 0 && a.length > 8 && a.length < 13) tulis(k, a.slice(8));
    }
    function gantiDesa() {
      var k = kode(), a = angka(nib.value);
      /* yang tadi terisi otomatis mengikuti desa yang baru */
      if (nib.value && nib.value === otomatis) {
        if (k) tulis(k, a.slice(8));
        else { nib.value = a.slice(8); otomatis = ""; }
      } else if (!a && k) tulis(k, "");
      else lengkapi();
    }

    function periksa() {
      var ini = ++giliran, k = kode(), a = angka(nib.value), beda = "";
      if (k && a.length === 13 && a.indexOf(k) !== 0) {
        beda = "<b>Kode NIB tidak cocok dengan desanya.</b> Kode desa yang dipilih " +
          escOcr(k.replace(/(..)(?=.)/g, "$1.")) + ".";
      }
      function tampil(dobel) {
        wadah.hidden = !(beda || dobel);
        wadah.innerHTML = wadah.hidden ? "" : '<div class="pesan ingat" style="margin:0"><div>' +
          [beda, dobel].filter(Boolean).join("<br>") + "</div></div>";
      }
      tampil("");
      if (!a || a === k) return;
      fetch("/berkas/nib/cek?nib=" + encodeURIComponent(nib.value) + "&desa_id=" +
        encodeURIComponent(desa.value) + "&kecuali=" + encodeURIComponent(wadah.dataset.kecuali), {
        credentials: "same-origin", headers: { Accept: "application/json" }
      }).then(function (r) { return r.ok && !r.redirected ? r.json() : { kembar: [] }; })
        .then(function (j) {
          if (ini !== giliran || !j.kembar.length) return;
          tampil("<b>NIB ini sudah dipakai berkas lain:</b> " + j.kembar.map(function (b) {
            var nama = "Berkas #" + String(b.id).padStart(4, "0") +
              (b.nomor_berkas ? " (No. " + escOcr(b.nomor_berkas) + ")" : "");
            return (b.boleh_buka ? '<a href="/berkas/' + b.id + '" target="_blank" rel="noopener">' +
              nama + "</a>" : nama + ", milik petugas lain") +
              (b.desa ? ", " + escOcr(b.desa) : "");
          }).join("; ") + ". Pastikan bukan input dobel.");
        }).catch(function () { /* peringatan saja; pemeriksaan berkas tetap menyebutnya */ });
    }

    desa.addEventListener("change", function () { gantiDesa(); periksa(); });
    nib.addEventListener("change", function () { lengkapi(); periksa(); });
    /* Ctrl+S menyimpan tanpa meninggalkan kotaknya */
    if (nib.form) nib.form.addEventListener("submit", function () {
      if (nib.value !== nib.defaultValue) lengkapi();
    });
  }

  /* ------------- hitung selisih luas langsung ------------- */
  function pasangLuas() {
    var pbt = document.getElementById("f_luas_pbt");
    var surat = document.getElementById("f_luas_surat");
    var hasil = document.getElementById("f_selisih");
    if (!pbt || !surat || !hasil) return;
    function hitung() {
      var a = parseInt(pbt.value || "0", 10), b = parseInt(surat.value || "0", 10);
      if (!pbt.value || !surat.value) { hasil.value = ""; return; }
      var s = a - b;
      hasil.value = (s === 0 ? "tidak ada selisih"
        : (s > 0 ? "+" : "") + s.toLocaleString("id-ID") + " m²");
    }
    pbt.addEventListener("input", hitung);
    surat.addEventListener("input", hitung);
    hitung();
  }

  /* ------------- pencarian tabel di sisi klien ------------- */
  /* Kotak cari dan tab status menyaring tabel yang sama, jadi keduanya
     dihitung sekali dalam terapkan(). */
  function pasangSaring() {
    var kotak = document.getElementById("saring");
    var tapis = document.querySelector(".tab.tapis");
    if (!kotak && !tapis) return;
    var status = "";

    function terapkan() {
      var q = kotak ? kotak.value.toLowerCase().trim() : "";
      var n = 0;
      document.querySelectorAll("tbody tr[data-cari]").forEach(function (tr) {
        var cocok = (!q || tr.dataset.cari.indexOf(q) >= 0) &&
                    (!status || tr.dataset.status === status);
        tr.hidden = !cocok;
        if (cocok) n++;
      });
      var info = document.getElementById("jumlah-tampil");
      /* Satuannya ikut halaman: daftar berkas menghitung "berkas", daftar
         pradaftar menghitung "pradaftar". Halaman yang menyebutkannya lewat
         data-satuan; yang tidak, tetap "berkas" seperti dulu. */
      if (info) info.textContent = n + " " + (info.dataset.satuan || "berkas");
      var kosong = document.querySelector(".tak-cocok");
      if (kosong) kosong.hidden = n > 0;
    }

    if (kotak) kotak.addEventListener("input", terapkan);
    if (tapis) {
      tapis.addEventListener("click", function (ev) {
        var b = ev.target.closest("button[data-status]");
        if (!b) return;
        status = b.dataset.status;
        tapis.querySelectorAll("button").forEach(function (x) {
          x.classList.toggle("aktif", x === b);
          x.setAttribute("aria-pressed", x === b ? "true" : "false");
        });
        try { sessionStorage.setItem("tapis-status", status); } catch (e) {}
        terapkan();
      });
      var simpan = "";
      try { simpan = sessionStorage.getItem("tapis-status") || ""; } catch (e) {}
      var awal = tapis.querySelector('button[data-status="' + simpan + '"]') ||
                 tapis.querySelector("button");
      if (awal) awal.click();
    }
    terapkan();
  }

  /* ------------- saringan daftar berkas (sisi server) ------------- */
  /* Dropdown langsung mengirim formulirnya begitu diganti — tidak perlu
     menekan tombol lagi. Isian kosong dimatikan sebelum dikirim supaya
     alamatnya tidak penuh "?hak=&status=&kegiatan=". Pilihan "per halaman"
     ada di bawah tabel tapi ikut formulir ini lewat atribut form=. */
  function pasangSaringanServer() {
    var form = document.querySelector("form[data-saring-otomatis]");
    if (!form) return;
    form.addEventListener("submit", function () {
      Array.prototype.forEach.call(form.elements, function (el) {
        if (el.name && !el.value) el.disabled = true;
      });
      form.classList.add("memuat");
    });
    /* Kembali lewat tombol Back memulihkan halaman dari singgahan beserta
       isian yang tadi dimatikan; hidupkan lagi. */
    window.addEventListener("pageshow", function () {
      Array.prototype.forEach.call(form.elements, function (el) { el.disabled = false; });
      form.classList.remove("memuat");
    });
    document.addEventListener("change", function (ev) {
      var el = ev.target;
      if (el.tagName === "SELECT" && el.form === form) {
        /* Ganti kecamatan: desa yang tadi dipilih belum tentu ada di sana. */
        if (el.name === "kec" && form.elements.desa) form.elements.desa.value = "";
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
      }
    });
    /* Esc di kotak cari yang terisi: kosongkan lalu cari ulang. */
    var cari = form.querySelector('input[type="search"]');
    if (cari) cari.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && cari.defaultValue) {
        cari.value = "";
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
      }
    });
  }

  /* ------------- Ctrl+S menyimpan formulir ------------- */
  /* Hanya pada formulir bertanda data-simpan-pintas (berkas & pradaftar yang
     boleh diubah). Kirimnya lewat requestSubmit(tombol Simpan), jadi sama
     persis dengan mengklik tombolnya: validasi peramban ikut jalan dan
     nilai tombolnya ikut terkirim. */
  function pasangSimpanPintas() {
    var form = document.querySelector("form[data-simpan-pintas]");
    if (!form) return;
    var mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
    if (mac) document.querySelectorAll("kbd.pintas").forEach(function (k) {
      k.textContent = "⌘S";
      if (k.parentNode.title) k.parentNode.title = "Simpan (⌘S)";
    });
    var terkirim = false;

    form.addEventListener("submit", function (ev) {
      terkirim = true;
      var t = ev.submitter ||
              document.querySelector('button.utama[type="submit"][form="' + form.id + '"]');
      if (t) t.classList.add("sibuk");
    });
    /* Tombol yang pekerjaannya lama (Siap koreksi merakit tiga PDF, ±1 menit):
       klik kedua membuat putaran kedua yang membatalkan yang pertama. */
    document.querySelectorAll("button[data-sekali]").forEach(function (b) {
      var f = b.form;
      if (!f) return;
      f.addEventListener("submit", function (ev) {
        if (f.dataset.terkirim) { ev.preventDefault(); return; }
        f.dataset.terkirim = "1";
        b.classList.add("sibuk");
        b.setAttribute("aria-disabled", "true");
      });
    });
    window.addEventListener("pageshow", function () {
      terkirim = false;
      document.querySelectorAll("form[data-terkirim]").forEach(function (f) { delete f.dataset.terkirim; });
      document.querySelectorAll(".btn.sibuk").forEach(function (b) { b.classList.remove("sibuk"); });
    });

    /* Isian tak sah yang tersembunyi di tab lain membuat peramban diam saja;
       bukakan tabnya supaya pesan validasinya kelihatan. */
    form.addEventListener("invalid", function (ev) {
      var panel = ev.target.closest(".panel");
      var tab = panel && document.getElementById("t-" + panel.id);
      if (tab && !panel.classList.contains("aktif")) tab.click();
    }, true);

    document.addEventListener("keydown", function (ev) {
      if (!(ev.ctrlKey || ev.metaKey) || ev.altKey || ev.shiftKey) return;
      if ((ev.key || "").toLowerCase() !== "s") return;
      ev.preventDefault();              /* jangan buka dialog "Simpan halaman" */
      if (terkirim || ev.repeat) return;
      var tombol = document.querySelector(
        'button.utama[type="submit"][form="' + form.id + '"]');
      if (form.requestSubmit) form.requestSubmit(tombol || undefined);
      else form.submit();
    });
  }

  /* ------------- konfirmasi tindakan ------------- */
  /* Didengarkan di tingkat dokumen supaya tombol pada potongan yang baru
     diambil (kartu lipat) ikut tertangani tanpa dipasangi ulang. */
  function pasangKonfirmasi() {
    document.addEventListener("click", function (ev) {
      var el = ev.target.closest("[data-konfirmasi]");
      if (el && !window.confirm(el.dataset.konfirmasi)) ev.preventDefault();
    });
  }

  /* ------------- kartu lipat, isinya diambil saat dibuka ------------- */
  var KUNCI_LIPAT = "lipat-terbuka";

  function ingatan() {
    try { return JSON.parse(localStorage.getItem(KUNCI_LIPAT) || "[]"); } catch (e) { return []; }
  }

  function ingat(id, buka) {
    var daftar = ingatan().filter(function (x) { return x !== id; });
    if (buka) daftar.push(id);
    try { localStorage.setItem(KUNCI_LIPAT, JSON.stringify(daftar.slice(-12))); } catch (e) {}
  }

  /* Isi kartu diambil sekali saja, saat kartunya pertama kali dibuka. */
  function muatIsi(kartu) {
    if (!kartu || kartu.dataset.terisi === "1") return;
    var kepala = kartu.querySelector(".lipat-kepala");
    var isi = kartu.querySelector(".lipat-isi");
    var alamat = kepala && kepala.getAttribute("data-muat");
    if (!alamat) return;
    kartu.dataset.terisi = "1";
    isi.innerHTML = '<div class="lipat-tunggu"><span class="putar"></span>Memuat…</div>';
    fetch(alamat, { credentials: "same-origin" })
      .then(function (r) {
        if (r.status === 401) throw new Error("sesi");
        /* Tanpa penanda ini yang diterima bukan potongan kartu — jangan disuntikkan. */
        if (!r.ok || !r.headers.get("X-Potongan")) throw new Error(r.status);
        return r.text();
      })
      .then(function (teks) { isi.innerHTML = teks; })
      .catch(function (galat) {
        kartu.dataset.terisi = "";
        isi.innerHTML = galat && galat.message === "sesi"
          ? '<div class="lipat-galat"><span>Sesi sudah habis.</span>' +
            '<a class="btn kecil" href="/masuk">Masuk lagi</a></div>'
          : '<div class="lipat-galat"><span>Isi bagian ini gagal diambil.</span>' +
            '<button type="button" class="btn kecil" data-ulang>Coba lagi</button></div>';
      });
  }

  function setelLipat(kartu, buka, simpan) {
    var kepala = kartu.querySelector(".lipat-kepala");
    var isi = kartu.querySelector(".lipat-isi");
    kartu.classList.toggle("terbuka", buka);
    kepala.setAttribute("aria-expanded", buka ? "true" : "false");
    isi.hidden = !buka;
    if (simpan !== false) ingat(kartu.id, buka);
    if (buka) muatIsi(kartu);
  }

  function pasangLipat() {
    var semua = document.querySelectorAll(".lipat");
    if (!semua.length) return;

    document.addEventListener("click", function (ev) {
      if (ev.button || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      var ulang = ev.target.closest("[data-ulang]");
      if (ulang) { muatIsi(ulang.closest(".lipat")); return; }
      var kepala = ev.target.closest(".lipat-kepala");
      if (!kepala) return;
      ev.preventDefault();
      var kartu = kepala.closest(".lipat");
      setelLipat(kartu, !kartu.classList.contains("terbuka"));
    });

    /* Yang sudah dirakit server dalam keadaan terbuka tak perlu diambil ulang. */
    semua.forEach(function (kartu) {
      if (kartu.classList.contains("terbuka")) {
        kartu.dataset.terisi = "1";
        ingat(kartu.id, true);
      }
    });

    /* Buka lagi bagian yang terakhir dipakai petugas. */
    ingatan().forEach(function (id) {
      var kartu = document.getElementById(id);
      if (kartu && kartu.classList.contains("lipat") && !kartu.classList.contains("terbuka"))
        setelLipat(kartu, true, false);
    });

    var sasaran = location.hash && document.querySelector(location.hash);
    if (sasaran && sasaran.classList && sasaran.classList.contains("lipat")) {
      setelLipat(sasaran, true);
      sasaran.scrollIntoView();
    }
  }

  /* ------------- saring isi satu kartu ------------- */
  /* Kotak cari dan saringan keadaan (.tapis-lipat) menunjuk wadah yang sama
     lewat id-nya; baris tampil bila cocok dengan keduanya. Keduanya
     didengarkan di tingkat dokumen karena isi kartu baru datang belakangan. */
  function saringWadah(id) {
    var wadah = document.getElementById(id);
    if (!wadah) return;
    var kotak = document.querySelector('input[data-saring="' + id + '"]');
    var tombol = document.querySelector('.tapis-lipat[data-tapis="' + id + '"] button.aktif');
    var q = kotak ? kotak.value.toLowerCase().trim() : "";
    var status = tombol ? tombol.dataset.status : "", n = 0;
    wadah.querySelectorAll("[data-cari]").forEach(function (el) {
      var cocok = (!q || el.dataset.cari.indexOf(q) >= 0) &&
                  (!status || el.dataset.status === status);
      el.hidden = !cocok;
      if (cocok) n++;
    });
    var info = kotak && kotak.parentNode.querySelector("[data-jumlah]");
    if (info) info.textContent = n + " " + info.dataset.jumlah;
    var kosong = (wadah.parentNode || wadah).querySelector(".tak-cocok");
    if (kosong) kosong.hidden = n > 0;
  }

  function pasangSaringLipat() {
    document.addEventListener("input", function (ev) {
      var kotak = ev.target.closest("input[data-saring]");
      if (kotak) saringWadah(kotak.dataset.saring);
    });
    document.addEventListener("click", function (ev) {
      var b = ev.target.closest(".tapis-lipat button[data-status]");
      if (b) {
        var grup = b.parentNode;
        grup.querySelectorAll("button").forEach(function (x) {
          x.classList.toggle("aktif", x === b);
          x.setAttribute("aria-pressed", x === b ? "true" : "false");
        });
        saringWadah(grup.dataset.tapis);
        return;
      }
      /* isi klausa yang dipotong tiga baris */
      var bentang = ev.target.closest("[data-bentang]");
      if (bentang) {
        var isi = bentang.previousElementSibling;
        var buka = isi.classList.toggle("bentang");
        bentang.textContent = buka ? "Ringkas" : "Selengkapnya";
      }
    });
  }

  /* ------------- foto yang dipilih tapi belum disimpan ------------- */
  function pasangPratinjauFoto() {
    document.querySelectorAll("input[data-pratinjau-foto]").forEach(function (masukan) {
      var wadah = document.getElementById(masukan.dataset.pratinjauFoto);
      if (!wadah) return;
      var alamat = [];
      masukan.addEventListener("change", function () {
        alamat.forEach(function (u) { URL.revokeObjectURL(u); });
        alamat = [];
        wadah.textContent = "";
        Array.prototype.forEach.call(masukan.files || [], function (berkas) {
          var fig = document.createElement("figure");
          var img = document.createElement("img");
          var u = URL.createObjectURL(berkas);
          alamat.push(u);
          img.src = u;
          img.alt = "";
          var cap = document.createElement("figcaption");
          cap.textContent = berkas.name;
          fig.appendChild(img);
          fig.appendChild(cap);
          wadah.appendChild(fig);
        });
        if (masukan.files && masukan.files.length) {
          var info = document.createElement("div");
          info.className = "petunjuk";
          info.style.flexBasis = "100%";
          info.textContent = masukan.files.length + " foto siap diunggah — tekan Simpan.";
          wadah.appendChild(info);
        }
      });
    });
  }

  /* ---------- rincian Akta Ikrar Wakaf & Pengesahan Nazhir ---------- */
  /* Pratinjau frasa Menimbang SK huruf b dan c. Susunannya harus sama dengan
     frasa_akta_ikrar / frasa_pengesahan_nazhir di konteks.py. */
  var BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
               "Agustus", "September", "Oktober", "November", "Desember"];
  var NAMA_AKTA = {AIW: "Akta Ikrar Wakaf", APAIW: "Akta Pengganti Akta Ikrar Wakaf"};

  function tanggalPanjang(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
    return m ? m[3] + " " + BULAN[+m[2] - 1] + " " + m[1] : "";
  }

  function pasangRincianBaku() {
    var blok = {};
    document.querySelectorAll("[data-rincian-baku]").forEach(function (b) {
      blok[b.dataset.rincianBaku] = b;
    });
    if (!Object.keys(blok).length) return;

    function nilai(b, kolom) {
      var el = b.querySelector('[data-rincian="' + kolom + '"]');
      return el ? el.value.trim() : "";
    }
    function gabung(daftar) { return daftar.filter(Boolean).join(" "); }
    function oleh(b, akta) {
      var nama = nilai(b, "pejabat"), wil = nilai(b, "wilayah_pejabat");
      var jabatan = "Pejabat Pembuat " + akta + (wil ? " " + wil : "");
      return nama ? nama + " selaku " + jabatan : jabatan;
    }
    function frasa(kategori, b) {
      var ada = ["nomor", "tanggal", "pejabat", "wilayah_pejabat"].some(function (k) {
        return nilai(b, k);
      });
      if (!ada) return "";
      var tgl = tanggalPanjang(nilai(b, "tanggal")), nomor = nilai(b, "nomor");
      if (kategori === "akta_ikrar") {
        var akta = NAMA_AKTA[nilai(b, "jenis")] || NAMA_AKTA.AIW;
        return gabung([akta, tgl && "tanggal " + tgl, nomor && "Nomor " + nomor,
                       "yang dibuat oleh " + oleh(b, akta)]);
      }
      if (kategori === "akta_pf") {          // sama dengan konteks.frasa_akta_pf
        var notaris = nilai(b, "pejabat"), kota = nilai(b, "wilayah_pejabat");
        var di = kota ? " di " + kota : "";
        return gabung(["Akta Pernyataan Penguasaan Fisik", nomor && "nomor " + nomor,
                       tgl && "tanggal " + tgl,
                       notaris ? "yang dibuat dihadapan " + notaris + " selaku Notaris" + di
                         : kota ? "yang dibuat dihadapan Notaris" + di : ""]);
      }
      return gabung(["oleh " + oleh(b, "Akta Ikrar Wakaf"), tgl && "tanggal " + tgl,
                     nomor && "Nomor " + nomor]);
    }
    function segarkan(kategori) {
      var b = blok[kategori], sasaran = b && b.querySelector("[data-frasa]");
      if (!sasaran) return;
      var f = frasa(kategori, b);
      if (f) sasaran.textContent = f;           // tanpa rincian: biarkan teks dari server
      var ur = b.querySelector("textarea");
      if (ur && f) {
        ur.placeholder = kategori === "pengesahan_nazhir"
          ? "Surat Pengesahan Nazhir yang disahkan " + f : f;
      }
    }

    Object.keys(blok).forEach(function (kategori) {
      blok[kategori].addEventListener("input", function () { segarkan(kategori); });
      blok[kategori].addEventListener("change", function () { segarkan(kategori); });
    });

    var tombol = document.querySelector("[data-salin-ppaiw]");
    if (tombol && blok.akta_ikrar && blok.pengesahan_nazhir) {
      tombol.addEventListener("click", function () {
        ["pejabat", "wilayah_pejabat"].forEach(function (k) {
          var dari = blok.akta_ikrar.querySelector('[data-rincian="' + k + '"]');
          var ke = blok.pengesahan_nazhir.querySelector('[data-rincian="' + k + '"]');
          if (dari && ke && dari.value.trim()) ke.value = dari.value.trim();
        });
        segarkan("pengesahan_nazhir");
      });
    }
  }

  /* ------------- tombol Cetak pada halaman pratinjau ------------- */
  function pasangCetak() {
    var tombol = document.querySelector("[data-cetak]");
    if (!tombol) return;
    tombol.addEventListener("click", function () {
      var bingkai = document.getElementById(tombol.dataset.cetak);
      /* Peramban modern bisa mencetak PDF di dalam iframe sealamat. Kalau
         penampil PDF-nya menolak - beberapa versi Firefox dan Safari begitu -
         PDF-nya dibuka di tab sendiri supaya penampil bawaan peramban yang
         menyediakan tombol cetaknya. */
      try {
        if (bingkai && bingkai.contentWindow) {
          bingkai.contentWindow.focus();
          bingkai.contentWindow.print();
          return;
        }
      } catch (e) { /* lintas-asal atau penampil menolak: jatuh ke bawah */ }
      window.open(tombol.dataset.pdf, "_blank", "noopener");
    });
  }

  /* ------------- daftar kelengkapan pradaftar ------------- */
  /* Keadaan tiap butir dihitung ulang di sini begitu pilihannya diganti,
     supaya petugas loket langsung tahu apa yang masih kurang tanpa menyimpan
     dulu. Aturannya CERMIN pradaftar._nilai, _kurang, _koreksi, dan progres
     di sisi server — kalau salah satunya diubah, yang lain ikut diubah.
     Keputusan yang mengikat (terima, cetak) tetap hitungan server. */
  var ADA = 1, TIDAK_BERLAKU = 2, KOREKSI = 3;

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function pohonPeriksa(akar) {
    var simpul = {}, daftar = [], puncak = [];
    akar.querySelectorAll(".periksa-baris[data-butir]").forEach(function (el) {
      var n = { id: el.dataset.butir, el: el, induk: el.dataset.induk || "",
                sifat: el.dataset.sifat, wajib: el.dataset.wajib === "1",
                berlaku: el.dataset.berlaku === "1", label: el.dataset.label,
                anak: [] };
      simpul[n.id] = n;
      daftar.push(n);
      var ind = simpul[n.induk];
      n.indukN = ind || null;
      (ind ? ind.anak : puncak).push(n);
    });
    return { daftar: daftar, puncak: puncak };
  }

  function bacaJawab(n) {
    var r = n.el.querySelector('input[type="radio"]:checked');
    n.dijawab = !!r;
    n.ada = r ? parseInt(r.value, 10) : 0;
    var c = n.el.querySelector(".periksa-koreksi input");
    n.catatan = c ? c.value.trim() : "";
  }

  function nilai(n) {                             /* = pradaftar._nilai */
    n.anak.forEach(nilai);
    if (!n.berlaku || n.ada === TIDAK_BERLAKU) return (n.status = "lewat");
    if (!n.anak.length) {
      if (n.ada === ADA) n.status = "ada";
      else if (n.ada === KOREKSI) n.status = "koreksi";
      else if (n.sifat === "alternatif") n.status = "lewat";
      else n.status = n.wajib ? "kurang" : "lewat";
      return n.status;
    }
    var berlaku = n.anak.filter(function (a) { return a.berlaku; });
    var pilihan = berlaku.filter(function (a) { return a.sifat === "alternatif"; });
    var tetap = berlaku.filter(function (a) { return a.sifat !== "alternatif"; });
    var cukup = !pilihan.length || pilihan.some(function (a) { return a.status === "ada"; });
    var tetapOk = tetap.every(function (a) { return a.status !== "kurang"; });
    var koreksi = berlaku.some(function (a) { return a.status === "koreksi"; });
    if (!tetapOk) n.status = n.wajib ? "kurang" : "lewat";
    else if (!cukup) n.status = koreksi ? "koreksi" : (n.wajib ? "kurang" : "lewat");
    else n.status = koreksi ? "koreksi" : "ada";
    return n.status;
  }

  function kurangDari(puncak) {                   /* = pradaftar._kurang */
    var hasil = [];
    (function telusur(simpul) {
      simpul.forEach(function (n) {
        if (n.status !== "kurang") return;
        if (n.anak.length && n.anak.some(function (a) {
              return a.sifat === "alternatif" && a.berlaku; })) hasil.push(n);
        else if (n.anak.length) telusur(n.anak);
        else hasil.push(n);
      });
    })(puncak);
    return hasil;
  }

  function koreksiDari(puncak) {                  /* = pradaftar._koreksi */
    var hasil = [];
    (function telusur(simpul) {
      simpul.forEach(function (n) {
        if (n.anak.length) telusur(n.anak);
        else if (n.status === "koreksi") hasil.push(n);
      });
    })(puncak);
    return hasil;
  }

  function bisaCentang(n) { return n.berlaku && n.sifat !== "judul"; }

  function progresDari(daftar) {                  /* = pradaftar.progres */
    var satuan = {}, urut = [];
    daftar.forEach(function (n) {
      if (!bisaCentang(n)) return;
      var k = n.sifat === "alternatif" ? "g" + n.induk : "b" + n.id;
      if (!satuan[k]) { satuan[k] = []; urut.push(k); }
      satuan[k].push(n);
    });
    var sudah = 0;
    urut.forEach(function (k) {
      var isi = satuan[k];
      var ok = k.charAt(0) === "b" ? isi[0].dijawab :
        isi.some(function (x) { return x.dijawab && (x.ada === ADA || x.ada === KOREKSI); }) ||
        isi.every(function (x) { return x.dijawab; });
      if (ok) sudah++;
    });
    return { sudah: sudah, semua: urut.length, satuan: satuan, urut: urut };
  }

  function belumDiperiksa(n) {                    /* = web._belum_diperiksa */
    if (n.anak.length) return !n.anak.some(function (a) { return a.berlaku && a.dijawab; });
    return !n.dijawab;
  }

  var CAP_GRUP = {                                /* = web._cap_grup */
    ada: '<span class="cap hijau">terpenuhi</span>',
    kurang: '<span class="cap merah">belum</span>',
    koreksi: '<span class="cap kuning">perlu koreksi</span>'
  };

  function ringkasPeriksa(kurang, koreksi) {      /* = web._ringkas_periksa */
    function tautan(n, tambahan) {
      return '<li><a href="#butir-' + n.id + '" data-lompat="' + n.id + '">' +
             esc(n.label) + "</a>" + (tambahan || "") + "</li>";
    }
    var h = "";
    if (kurang.length) h += '<div class="pesan galat"><div class="teks"><b>' + kurang.length +
      ' belum lengkap.</b> Berkas belum bisa diterima di loket.<ul class="rapat">' +
      kurang.map(function (n) {
        return tautan(n, belumDiperiksa(n) ? ' <span class="petunjuk">· belum diperiksa</span>' : "");
      }).join("") + "</ul></div></div>";
    if (koreksi.length) h += '<div class="pesan ingat"><div class="teks"><b>' + koreksi.length +
      ' perlu koreksi.</b> Suratnya ada, tetapi harus diperbaiki pemohon dulu.<ul class="rapat">' +
      koreksi.map(function (n) {
        return tautan(n, n.catatan ? " — <i>" + esc(n.catatan) + "</i>"
                                   : " — <i>catatannya belum diisi</i>");
      }).join("") + "</ul></div></div>";
    return h || '<div class="pesan baik"><div class="teks"><b>Kelengkapan terpenuhi.</b> ' +
                'Berkas siap diterima di loket.</div></div>';
  }

  function pasangPeriksa() {
    var akar = document.querySelector("[data-periksa]");
    if (!akar) return;
    var pohon = pohonPeriksa(akar);
    if (!pohon.daftar.length) return;
    var tapis = "", hasil = null;
    var kosong = akar.querySelector("[data-periksa-kosong]");
    var ringkasTunda = null;

    function hitung(ringkasSegera) {
      pohon.daftar.forEach(bacaJawab);
      pohon.puncak.forEach(nilai);
      var kurang = kurangDari(pohon.puncak), koreksi = koreksiDari(pohon.puncak);
      var p = progresDari(pohon.daftar);
      hasil = { kurang: kurang, koreksi: koreksi, p: p };

      pohon.daftar.forEach(function (n) {
        var el = n.el;
        el.classList.toggle("kurang", n.status === "kurang");
        el.classList.toggle("koreksi", n.status === "koreksi");
        el.classList.toggle("belum", bisaCentang(n) && !n.dijawab);
        var cap = el.querySelector("[data-cap]");
        if (cap && n.berlaku) cap.innerHTML = CAP_GRUP[n.status] || "";
        /* Catatan koreksi wajib diisi: surat pengembalian tanpa catatan tidak
           memberi tahu pemohon apa yang harus diperbaiki. */
        var c = el.querySelector(".periksa-koreksi input");
        if (c && !c.disabled) c.required = n.ada === KOREKSI;
      });

      var persen = p.semua ? Math.round(100 * p.sudah / p.semua) : 100;
      akar.querySelectorAll("[data-progres]").forEach(function (b) {
        b.querySelector("[data-progres-sudah]").textContent = p.sudah;
        b.querySelector("[data-progres-semua]").textContent = p.semua;
        b.querySelector("[data-progres-persen]").textContent = persen + "%";
        var bar = b.querySelector(".progres");
        bar.setAttribute("aria-valuenow", p.sudah);
        bar.firstElementChild.style.width = persen + "%";
        b.classList.toggle("penuh", p.sudah === p.semua);
      });
      var n = function (s, v) {
        akar.querySelectorAll('[data-hitung="' + s + '"]').forEach(function (x) {
          x.textContent = v;
        });
      };
      n("belum", p.semua - p.sudah);
      n("masalah", kurang.length + koreksi.length);

      /* Ringkasan ditunda sebentar selagi catatan diketik, supaya daftar
         tautannya tidak berkedip tiap huruf. */
      clearTimeout(ringkasTunda);
      var tulis = function () {
        akar.querySelectorAll("[data-periksa-ringkas]").forEach(function (r) {
          r.innerHTML = ringkasPeriksa(kurang, koreksi);
        });
      };
      if (ringkasSegera) tulis(); else ringkasTunda = setTimeout(tulis, 300);

      var lencana = document.querySelector("[data-lencana-periksa]");
      if (lencana) {
        var sisa = kurang.length + koreksi.length;
        lencana.textContent = sisa ? sisa : "✓";
        lencana.classList.toggle("merah", !!sisa);
        lencana.classList.toggle("hijau", !sisa);
      }
      saring();
    }

    function tampilMenurut(n) {
      if (tapis === "belum") return bisaCentang(n) && !n.dijawab &&
        !(n.sifat === "alternatif" && selesaiKelompok(n));
      if (tapis === "masalah") {
        if (n.status === "kurang" || n.status === "koreksi") return true;
        return !!(n.indukN && n.indukN.status === "kurang" && n.sifat === "alternatif");
      }
      return true;
    }

    function selesaiKelompok(n) {
      var isi = hasil.p.satuan["g" + n.induk] || [];
      return isi.some(function (x) { return x.dijawab && (x.ada === ADA || x.ada === KOREKSI); });
    }

    function saring() {
      var tampil = {};
      pohon.daftar.forEach(function (n) {
        if (!tapis || tampilMenurut(n)) {
          /* Induknya ikut tampil, supaya butir "b." tidak kehilangan
             konteks grup yang menaunginya. */
          for (var x = n; x; x = x.indukN) tampil[x.id] = true;
        }
      });
      var ada = 0;
      pohon.daftar.forEach(function (n) {
        n.el.hidden = !tampil[n.id];
        if (tampil[n.id]) ada++;
      });
      if (kosong) kosong.hidden = ada > 0;
    }

    function lompat(el) {
      if (!el) return;
      el.hidden = false;
      el.scrollIntoView({ block: "center", behavior: "smooth" });
      el.classList.remove("sorot");
      void el.offsetWidth;                        /* ulang animasinya */
      el.classList.add("sorot");
      var r = el.querySelector('input[type="radio"]:checked') ||
              el.querySelector('input[type="radio"]');
      if (r) r.focus({ preventScroll: true });
    }

    function berikutnyaBelum(dari) {
      var mulai = dari ? pohon.daftar.indexOf(dari) + 1 : 0;
      var urut = pohon.daftar.slice(mulai).concat(pohon.daftar.slice(0, mulai));
      for (var i = 0; i < urut.length; i++) {
        var n = urut[i];
        if (bisaCentang(n) && !n.dijawab && n !== dari &&
            !(n.sifat === "alternatif" && selesaiKelompok(n))) return n;
      }
      return null;
    }

    akar.addEventListener("change", function (ev) {
      if (ev.target.type === "radio") hitung(true);
    });
    akar.addEventListener("input", function (ev) {
      if (ev.target.closest(".periksa-koreksi")) hitung(false);
    });

    akar.addEventListener("click", function (ev) {
      var t = ev.target.closest("[data-tapis]");
      if (t) {
        tapis = t.dataset.tapis;
        akar.querySelectorAll("[data-tapis]").forEach(function (b) {
          var ya = b.dataset.tapis === tapis;
          b.classList.toggle("aktif", ya);
          b.setAttribute("aria-pressed", ya ? "true" : "false");
        });
        saring();
        return;
      }
      if (ev.target.closest("[data-ke-belum]")) {
        var kini = document.activeElement && document.activeElement.closest &&
                   document.activeElement.closest(".periksa-baris");
        var dari = kini && pohon.daftar.filter(function (n) { return n.el === kini; })[0];
        var n = berikutnyaBelum(dari);
        if (n) lompat(n.el);
        return;
      }
      var a = ev.target.closest("[data-lompat]");
      if (a) {
        ev.preventDefault();                      /* jangan ganggu #hash milik tab */
        var el = document.getElementById("butir-" + a.dataset.lompat);
        if (el) {
          var panel = el.closest(".panel");
          var tab = panel && document.getElementById("t-" + panel.id);
          if (tab && !panel.classList.contains("aktif")) tab.click();
          if (el.hidden) { tapis = ""; akar.querySelector('[data-tapis=""]').click(); }
          lompat(el);
        }
      }
    });

    /* 1 / 2 / 3 saat fokus di salah satu pilihan: Ada / Perlu koreksi / Tidak
       Ada. Sesudah Ada atau Tidak Ada kursor pindah ke butir berikutnya yang
       belum; sesudah Perlu koreksi kursor masuk ke kotak catatannya. */
    var daftarEl = akar.querySelector(".periksa");
    if (akar.closest(".fokus") && daftarEl) daftarEl.classList.add("pintas-tampil");
    akar.addEventListener("keydown", function (ev) {
      var r = ev.target;
      if (r.type !== "radio" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      var nilaiKunci = { "1": ADA, "2": KOREKSI, "3": 0 }[ev.key];
      if (nilaiKunci === undefined) return;
      ev.preventDefault();
      var baris = r.closest(".periksa-baris");
      var pilih = baris.querySelector('input[type="radio"][value="' + nilaiKunci + '"]');
      if (!pilih || pilih.disabled) return;
      pilih.checked = true;
      pilih.dispatchEvent(new Event("change", { bubbles: true }));
      if (nilaiKunci === KOREKSI) {
        var c = baris.querySelector(".periksa-koreksi input");
        if (c) c.focus();
        return;
      }
      var kini = pohon.daftar.filter(function (n) { return n.el === baris; })[0];
      var n = berikutnyaBelum(kini);
      if (n) lompat(n.el); else pilih.focus();
    });

    /* Enter di kotak catatan koreksi: lanjut ke butir berikutnya, bukan
       mengirim formulir tanpa sengaja. */
    akar.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || !ev.target.closest(".periksa-koreksi")) return;
      if (ev.target.list && ev.target.value === "") return;   /* biar datalist */
      ev.preventDefault();
      var baris = ev.target.closest(".periksa-baris");
      var kini = pohon.daftar.filter(function (n) { return n.el === baris; })[0];
      var n = berikutnyaBelum(kini);
      if (n) lompat(n.el);
    });

    hitung(false);
  }

  /* ------------- banyak surat dalam satu butir ------------- */
  /* Butir `jamak` (mis. Akta pemindahan hak, Surat bukti perolehan lainnya)
     menampilkan sederet kotak bernama sama. "+ Tambah surat" menyalin baris
     dari <template>; mengetik di kotak yang pilihannya belum dicentang
     langsung mencentang Ada — surat yang namanya diketik jelas dibawa. */
  function nomoriSurat(wadah) {
    wadah.querySelectorAll(":scope > .surat-baris").forEach(function (b, i) {
      b.querySelector(".surat-no").textContent = (i + 1) + ".";
      b.querySelector("input").setAttribute("aria-label", "Surat ke-" + (i + 1));
    });
    var t = wadah.querySelector("[data-tambah-surat]");
    if (t) t.textContent = wadah.querySelector(":scope > .surat-baris")
      ? "+ Tambah surat" : "+ Rincian surat";
  }

  function tambahSurat(wadah) {
    var baru = wadah.querySelector("template").content.firstElementChild.cloneNode(true);
    wadah.insertBefore(baru, wadah.querySelector("template"));
    nomoriSurat(wadah);
    baru.querySelector("input").focus();
  }

  function pasangSurat() {
    document.addEventListener("click", function (ev) {
      var t = ev.target.closest("[data-tambah-surat]");
      if (t) { tambahSurat(t.closest("[data-surat]")); return; }
      var h = ev.target.closest("[data-hapus-surat]");
      if (!h) return;
      var wadah = h.closest("[data-surat]");
      var baris = h.closest(".surat-baris");
      var lain = baris.nextElementSibling && baris.nextElementSibling.matches(".surat-baris")
        ? baris.nextElementSibling : baris.previousElementSibling;
      baris.remove();
      nomoriSurat(wadah);
      var f = lain && lain.querySelector && lain.querySelector("input");
      (f || wadah.querySelector("[data-tambah-surat]")).focus();
      wadah.dispatchEvent(new Event("input", { bubbles: true }));
    });

    document.addEventListener("input", function (ev) {
      var kotak = ev.target;
      if (!kotak.matches || !kotak.matches(".surat-baris input, .periksa-isian")) return;
      if (!kotak.value.trim()) return;
      var baris = kotak.closest(".periksa-baris");
      if (!baris || baris.querySelector('input[type="radio"]:checked')) return;
      var ada = baris.querySelector('input[type="radio"][value="1"]');
      if (ada && !ada.disabled) {
        ada.checked = true;
        ada.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });

    /* Enter di kotak surat tidak boleh mengirim formulir: pada butir jamak
       Enter membuka kotak surat berikutnya, selebihnya diabaikan. */
    document.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || !ev.target.matches) return;
      if (!ev.target.matches(".surat-baris input, .periksa-isian")) return;
      ev.preventDefault();
      var wadah = ev.target.closest("[data-surat]");
      if (wadah && ev.target.value.trim()) tambahSurat(wadah);
    });
  }

  /* ------------- susun formulir kelengkapan ------------- */
  /* Tombol panah dan formulir di tiap baris sudah cukup tanpa JavaScript.
     Di sini hanya: seret-lepas (dikirim ke rute geser yang sama dengan
     sasaran & posisi, lalu halaman dimuat ulang pada butir yang dipindah),
     saran bunyi butir, dan sorotan baris yang baru disimpan. */
  function pasangSusun() {
    var daftar = document.querySelector("[data-susun]");
    document.addEventListener("change", function (ev) {
      var s = ev.target.closest && ev.target.closest("[data-salin-ke]");
      if (!s || !s.value) return;
      var tujuan = document.getElementById(s.dataset.salinKe);
      if (tujuan) { tujuan.value = s.value; tujuan.focus(); }
      s.value = "";
    });
    /* Ubah / Batal: buka-tutup panel sunting di tempat, tanpa memuat ulang. */
    document.addEventListener("click", function (ev) {
      var t = ev.target.closest("[data-buka-sunting]");
      if (!t) return;
      var panel = document.getElementById(t.dataset.bukaSunting);
      if (!panel) return;
      ev.preventDefault();
      panel.hidden = !panel.hidden;
      var ubah = panel.parentNode.querySelector('.susun-aksi [data-buka-sunting]');
      if (ubah) {
        ubah.classList.toggle("aktif", !panel.hidden);
        ubah.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
      }
      if (!panel.hidden) {
        var isian = panel.querySelector("textarea");
        if (isian) isian.focus();
      } else if (ubah) ubah.focus();
    });
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest("[data-fokus]");
      if (!a) return;
      var el = document.getElementById(a.dataset.fokus);
      if (el) setTimeout(function () { el.focus(); }, 50);
    });
    if (location.hash && /^#s-\d+$/.test(location.hash)) {
      var b = document.querySelector(location.hash);
      if (b) { b.classList.add("sorot"); b.scrollIntoView({ block: "center" }); }
    }
    if (!daftar) return;

    var csrf = document.querySelector('input[name="_csrf"]');
    var seret = null;

    function posisi(ev, li) {
      var r = li.getBoundingClientRect();
      var y = (ev.clientY - r.top) / r.height;
      if (li.dataset.judul === "1" && y > 0.3 && y < 0.7) return "dalam";
      return y < 0.5 ? "sebelum" : "sesudah";
    }
    function bersihkan() {
      daftar.querySelectorAll(".tujuan-sebelum,.tujuan-sesudah,.tujuan-dalam")
        .forEach(function (x) {
          x.classList.remove("tujuan-sebelum", "tujuan-sesudah", "tujuan-dalam");
        });
    }

    daftar.querySelectorAll(".susun-baris[data-id]").forEach(function (li) {
      var pegang = li.querySelector(".susun-pegang");
      if (!pegang) return;
      /* Hanya pegangannya yang menyeret — teks dan isian tetap bisa diblok. */
      pegang.addEventListener("mousedown", function () { li.draggable = true; });
      li.addEventListener("dragstart", function (ev) {
        seret = li;
        li.classList.add("diseret");
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", li.dataset.id);
      });
      li.addEventListener("dragend", function () {
        li.draggable = false;
        li.classList.remove("diseret");
        bersihkan();
      });
    });

    daftar.addEventListener("dragover", function (ev) {
      var li = ev.target.closest(".susun-baris[data-id]");
      if (!seret || !li || li === seret) return;
      ev.preventDefault();
      bersihkan();
      li.classList.add("tujuan-" + posisi(ev, li));
    });
    daftar.addEventListener("dragleave", function (ev) {
      if (!daftar.contains(ev.relatedTarget)) bersihkan();
    });
    daftar.addEventListener("drop", function (ev) {
      var li = ev.target.closest(".susun-baris[data-id]");
      if (!seret || !li || li === seret) return;
      ev.preventDefault();
      var pos = posisi(ev, li), id = seret.dataset.id;
      bersihkan();
      var data = new URLSearchParams();
      data.set("sasaran", li.dataset.id);
      data.set("posisi", pos);
      if (csrf) data.set("_csrf", csrf.value);
      daftar.classList.add("sibuk");
      fetch(daftar.dataset.susun + id + "/geser", {
        method: "POST", body: data, credentials: "same-origin",
        headers: { "X-Diam": "1" }
      }).then(function (r) {
        if (r.ok) { location.hash = "s-" + id; location.reload(); return; }
        return r.text().then(function (t) { throw new Error(t || r.status); });
      }).catch(function (galat) {
        daftar.classList.remove("sibuk");
        var p = document.createElement("div");
        p.className = "pesan galat";
        p.textContent = "Gagal memindah butir: " + galat.message;
        daftar.parentNode.insertBefore(p, daftar);
      });
    });
  }

  /* ------------- peringatan perubahan belum tersimpan ------------- */
  /* ------------- ambil data dari aplikasi PHPT lewat NIB ------------- */
  /* Kartu [data-sinkron] di formulir Berkas/Pradaftar. Server menjawab isian
     yang namanya sama persis dengan nama medan formulir, jadi di sini cukup
     diisikan. Yang dari PHPT kosong tidak mengosongkan isian yang ada. */
  function pasangSinkron() {
    var kartu = document.querySelector("[data-sinkron]");
    if (!kartu) return;
    var form = kartu.closest("form");
    var nib = kartu.querySelector("[data-sinkron-nib]");
    var tombol = kartu.querySelector("[data-sinkron-ambil]");
    var wadah = kartu.querySelector("[data-sinkron-hasil]");
    if (!form || !nib || !tombol || !wadah) return;

    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }
    function pesan(kelas, html) {
      wadah.innerHTML = '<div class="pesan ' + kelas + '" style="margin:0"><div>' + html + "</div></div>";
    }
    function picu(el, jenis) { el.dispatchEvent(new Event(jenis, { bubbles: true })); }

    function isiMedan(nama, nilai) {
      var el = form.elements[nama];
      if (!el || el.disabled || nilai === null || nilai === undefined || nilai === "") return 0;
      nilai = String(nilai);
      if (el.tagName === "SELECT") {
        var ada = Array.prototype.some.call(el.options, function (o) { return o.value === nilai; });
        if (!ada) return 0;
      }
      if (el.value === nilai) return 0;
      el.value = nilai;
      el.classList.add("tersinkron");
      picu(el, "input");
      return 1;
    }

    function isiWilayah(isian) {
      var kec = document.getElementById("f_kecamatan");
      var desa = document.getElementById("f_desa");
      if (!desa || !isian.desa_id) return 0;
      if (kec && isian.kecamatan && kec.value !== String(isian.kecamatan)) {
        kec.value = String(isian.kecamatan);
        picu(kec, "change");                 // daftar desanya disusun ulang
        kec.classList.add("tersinkron");
      }
      if (desa.value === String(isian.desa_id)) return 0;
      desa.value = String(isian.desa_id);
      desa.dataset.terpilih = String(isian.desa_id);
      desa.classList.add("tersinkron");
      picu(desa, "change");                  // kode NIB dan pemeriksaan dobelnya
      return 1;
    }

    /* Riwayat hanya diisi bila barisnya masih kosong — riwayat yang sudah
       diketik petugas tidak ditimpa. */
    function isiRiwayat(poin) {
      var w = form.querySelector('[data-dinamis="riwayat"]');
      if (!w || !poin || !poin.length) return "";
      var terisi = Array.prototype.some.call(w.querySelectorAll('[name="riwayat_uraian"]'),
        function (t) { return t.value.trim() !== ""; });
      if (terisi) return "Riwayat penguasaan tidak diganti karena sudah terisi.";
      var contoh = w.querySelector("template");
      if (!contoh) return "";
      w.querySelectorAll(".baris").forEach(function (b) { b.remove(); });
      poin.forEach(function (p) {
        w.appendChild(document.importNode(contoh.content, true));
        var t = w.lastElementChild.querySelector('[name="riwayat_uraian"]');
        if (t) { t.value = p; t.classList.add("tersinkron"); }
      });
      nomori(w);
      return poin.length + " baris riwayat penguasaan diisi.";
    }

    function terapkan(h) {
      var n = 0;
      Object.keys(h.isian).forEach(function (k) {
        if (k !== "kecamatan" && k !== "desa_id") n += isiMedan(k, h.isian[k]);
      });
      n += isiWilayah(h.isian);
      var catatan = isiRiwayat(h.riwayat);
      picu(form, "change");                  // supaya penjaga "belum disimpan" tahu
      var daftar = (h.peringatan || []).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("");
      pesan(daftar ? "ingat" : "baik",
        "<b>" + n + " isian diisi dari PHPT" + (h.registrasi ? " (" + esc(h.registrasi) + ")" : "") +
        ".</b> " + esc(catatan) + " Periksa isian yang berwarna, lalu tekan <b>Simpan</b>." +
        (daftar ? '<ul style="margin:.4rem 0 0 1.1rem">' + daftar + "</ul>" : ""));
    }

    /* NIB yang sama di desa yang sama sudah ada di berkas lain: formulir
       ditahan dulu, petugas memilih membuka berkas lama atau tetap mengisi. */
    function tahan(h) {
      var daftar = h.sudah_ada.map(function (b) {
        var nama = "Berkas #" + String(b.id).padStart(4, "0") +
          (b.nomor_berkas ? " (No. " + esc(b.nomor_berkas) + ")" : "");
        return '<li><a href="/berkas/' + encodeURIComponent(b.id) + '" target="_blank" rel="noopener">' +
          nama + "</a> — NIB " + esc(b.nib) + ", Desa " + esc(b.desa) +
          (b.kecamatan ? ", Kec. " + esc(b.kecamatan) : "") + "</li>";
      }).join("");
      pesan("ingat", "<b>NIB ini sudah pernah disinkronisasi</b> di desa dan kecamatan yang sama:" +
        '<ul style="margin:.4rem 0 .5rem 1.1rem">' + daftar + "</ul>" +
        "Formulir belum diisi. " +
        '<button type="button" class="btn kecil" data-sinkron-tetap>Tetap isi formulir</button>');
      wadah.querySelector("[data-sinkron-tetap]").addEventListener("click", function () {
        terapkan(h);
      });
    }
    function pakai(h) {
      if (h.sudah_ada && h.sudah_ada.length) tahan(h); else terapkan(h);
    }

    function pilihan(hasil) {
      pesan("ingat", "<b>Ada " + hasil.length + " data dengan NIB itu.</b> Pilih yang benar:" +
        '<div style="display:grid;gap:.35rem;margin-top:.5rem">' +
        hasil.map(function (h, i) {
          return '<button type="button" class="btn kecil" style="justify-content:flex-start;text-align:left"' +
            ' data-sinkron-pilih="' + i + '">' + esc(h.ringkas) + "</button>";
        }).join("") + "</div>");
      wadah.querySelectorAll("[data-sinkron-pilih]").forEach(function (b) {
        b.addEventListener("click", function () { pakai(hasil[+b.dataset.sinkronPilih]); });
      });
    }

    function ambil() {
      var q = nib.value.trim();
      if (!q) { nib.focus(); return; }
      tombol.disabled = true;
      tombol.classList.add("sibuk");
      pesan("", "Menghubungi aplikasi PHPT…");
      fetch("/sinkron/nib?untuk=" + encodeURIComponent(kartu.dataset.sinkron) +
            "&nib=" + encodeURIComponent(q) +
            (kartu.dataset.sinkronKecuali ? "&kecuali=" + encodeURIComponent(kartu.dataset.sinkronKecuali) : ""),
            { headers: { Accept: "application/json" }, credentials: "same-origin" })
        .then(function (r) {
          if (r.status === 401) throw new Error("Sesi habis — muat ulang halaman lalu masuk lagi.");
          return r.json().catch(function () { throw new Error("Jawaban server tidak terbaca."); });
        })
        .then(function (j) {
          if (j.galat) { pesan("galat", esc(j.galat)); return; }
          var hasil = j.hasil || [];
          if (!hasil.length) pesan("ingat", "Tidak ada data dengan NIB <b>" + esc(q) + "</b> di aplikasi PHPT.");
          else if (hasil.length === 1) pakai(hasil[0]);
          else pilihan(hasil);
        })
        .catch(function (ex) { pesan("galat", esc(ex.message || ex)); })
        .then(function () { tombol.disabled = false; tombol.classList.remove("sibuk"); });
    }

    tombol.addEventListener("click", ambil);
    nib.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); ambil(); }   // jangan kirim formulirnya
    });
  }

  /* ------------- isi formulir dari dokumen: AIW (tab Pihak), PBT (tab Tanah) ------------- */
  /* Kartu [data-ocr="<jenis>"]. Gambar/PDF dibaca di peramban: PDF yang punya
     lapisan teks cukup dibaca pdf.js, selebihnya (foto, scan) di-OCR
     Tesseract.js. Pustakanya dimuat dari CDN hanya saat tombol Baca ditekan.
     Teksnya diurai server (/berkas/<jenis>/urai), dipratinjau, dan baru masuk
     formulir setelah tombol Terapkan — penyimpanannya tetap lewat Simpan biasa.
     Bagian yang berbeda per dokumen hanya pratinjau + penerapannya (OLAH_OCR). */
  var CDN_PDFJS = "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/";
  var CDN_TESSERACT = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js";
  var skripDimuat = {};

  function escOcr(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function picuOcr(el, jenis) { el.dispatchEvent(new Event(jenis, { bubbles: true })); }

  function muatSkrip(src) {
    if (!skripDimuat[src]) {
      skripDimuat[src] = new Promise(function (jadi, gagal) {
        var s = document.createElement("script");
        s.src = src;
        s.onload = jadi;
        s.onerror = function () {
          delete skripDimuat[src];
          gagal(new Error("Pustaka pembaca tidak bisa dimuat — periksa sambungan internet."));
        };
        document.head.appendChild(s);
      });
    }
    return skripDimuat[src];
  }

  function ocrGambar(gambar, pesan) {
    return muatSkrip(CDN_TESSERACT).then(function () {
      return window.Tesseract.recognize(gambar, "ind", {
        logger: function (m) {
          if (m.status === "recognizing text")
            pesan("", "Membaca tulisan… " + Math.round((m.progress || 0) * 100) + "%");
          else if (/load|initializ/i.test(m.status || ""))
            pesan("", "Menyiapkan pembaca tulisan (sekali saja, ±10 MB)…");
        }
      });
    }).then(function (h) { return h.data.text; });
  }

  /* PDF: lapisan teks dulu; bila kosong (hasil scan), halamannya digambar lalu di-OCR. */
  function bacaPdf(berkas, no, pesan) {
    return muatSkrip(CDN_PDFJS + "pdf.min.js").then(function () {
      var pdfjs = window.pdfjsLib;
      pdfjs.GlobalWorkerOptions.workerSrc = CDN_PDFJS + "pdf.worker.min.js";
      return berkas.arrayBuffer().then(function (buf) {
        return pdfjs.getDocument({ data: buf }).promise;
      });
    }).then(function (dok) {
      var n = Math.min(Math.max(1, no || 1), dok.numPages);
      return dok.getPage(n).then(function (hal) {
        return hal.getTextContent().then(function (isi) {
          var teks = isi.items.map(function (x) { return x.str + (x.hasEOL ? "\n" : " "); }).join("");
          if (teks.replace(/\s/g, "").length > 80) return teks;
          var vp = hal.getViewport({ scale: 2.5 });
          var kanvas = document.createElement("canvas");
          kanvas.width = vp.width;
          kanvas.height = vp.height;
          pesan("", "Halaman " + n + " berupa gambar — dibaca dengan OCR…");
          return hal.render({ canvasContext: kanvas.getContext("2d"), viewport: vp }).promise
            .then(function () { return ocrGambar(kanvas, pesan); });
        });
      });
    });
  }

  function bacaDokumen(berkas, no, pesan) {
    var pdf = berkas.type === "application/pdf" || /\.pdf$/i.test(berkas.name);
    if (pdf) return bacaPdf(berkas, no, pesan);
    if (/^image\//.test(berkas.type)) return ocrGambar(berkas, pesan);
    return Promise.reject(new Error("Pilih gambar (JPG/PNG) atau PDF."));
  }

  function setelMedan(el, nilai) {
    if (!el || el.disabled || nilai == null || nilai === "") return 0;
    nilai = String(nilai);
    if (el.tagName === "SELECT" && !Array.prototype.some.call(el.options, function (o) {
      return o.value === nilai; })) return 0;
    if (el.value === nilai) return 0;
    el.value = nilai;
    el.classList.add("tersinkron");
    picuOcr(el, "input");
    picuOcr(el, "change");
    return 1;
  }

  function daftarIngat(h) {
    var ingat = (h.peringatan || []).map(function (x) { return "<li>" + escOcr(x) + "</li>"; }).join("");
    return ingat ? '<div class="pesan ingat" style="margin:0 0 .6rem"><ul style="margin:0 0 0 1.1rem">' +
      ingat + "</ul></div>" : "";
  }

  /* ---- AIW: identitas Wakif/Nazhir/Saksi + nomor/tanggal/PPAIW akta ---- */
  var NAMA_PERAN = { wakif: "Wakif", nazhir: "Nazhir", saksi: "Saksi" };
  var KOLOM_AKTA = [["jenis", "Jenis"], ["nomor", "Nomor"], ["tanggal", "Tanggal"],
                    ["pejabat", "PPAIW"], ["wilayah_pejabat", "Wilayah PPAIW"]];

  function aiwPratinjau(h, k) {
    var akta = KOLOM_AKTA.filter(function (x) { return h.akta[x[0]]; });
    var baris = h.pihak.map(function (p, i) {
      var opsi = ['<option value="">— pilih —</option>'].concat(Object.keys(NAMA_PERAN).map(function (x) {
        return '<option value="' + x + '"' + (p.peran === x ? " selected" : "") + ">" + NAMA_PERAN[x] + "</option>";
      })).join("");
      var rinci = [p.nik && "NIK " + p.nik, p.ttl, p.pekerjaan, p.alamat].filter(Boolean).join(" · ");
      return '<tr><td><input type="checkbox" checked data-aiw-pakai="' + i + '"></td>' +
        '<td><select data-aiw-peran="' + i + '">' + opsi + "</select></td>" +
        "<td><b>" + escOcr(p.nama) + '</b><div class="petunjuk">' + escOcr(rinci) + "</div></td></tr>";
    }).join("");
    k.wadah.innerHTML = daftarIngat(h) +
      (akta.length ? '<label style="display:flex;gap:.4rem;align-items:center"><input type="checkbox" checked data-aiw-akta> ' +
        "<b>Akta:</b>&nbsp;" + akta.map(function (x) { return escOcr(x[1]) + " " + escOcr(h.akta[x[0]]); }).join(" · ") +
        "</label>" : "") +
      (baris ? '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th></th><th>Peran</th>' +
        "<th>Identitas terbaca</th></tr></thead><tbody>" + baris + "</tbody></table></div>" : "") +
      ((akta.length || baris) ?
        '<p class="petunjuk">Nazhir pertama mengisi kartu <b>Penerima hak</b>; selebihnya masuk ' +
        "<b>Pihak lain</b> (baris dengan NIK/nama yang sama diperbarui, bukan ditambah).</p>" +
        '<button type="button" class="btn utama kecil" data-ocr-terapkan>Terapkan ke formulir</button>' : "");
    return function terapkan() {
      var form = k.form, w = k.wadah, n = 0, pakai = [];
      h.pihak.forEach(function (p, i) {
        var cek = w.querySelector('[data-aiw-pakai="' + i + '"]');
        var peran = w.querySelector('[data-aiw-peran="' + i + '"]');
        if (cek && !cek.checked) return;
        pakai.push(Object.assign({}, p, { peran: (peran && peran.value) || "saksi" }));
      });
      var nazhir = pakai.filter(function (p) { return p.peran === "nazhir"; })[0];
      if (nazhir) {
        n += setelMedan(form.elements.penerima_jenis_subjek, "perorangan");
        ["nama", "nik", "ttl", "pekerjaan", "alamat", "jenis_kelamin"].forEach(function (x) {
          n += setelMedan(form.elements["penerima_" + x], nazhir[x]);
        });
      }
      pakai.forEach(function (p) {
        if (p === nazhir) return;
        var b = barisLain(form, p);
        if (!b) return;
        n += setelMedan(b.querySelector('[name="lain_peran"]'), p.peran);
        ["nama", "nik", "ttl", "pekerjaan", "alamat"].forEach(function (x) {
          n += setelMedan(b.querySelector('[name="lain_' + x + '"]'), p[x]);
        });
      });
      var cekAkta = w.querySelector("[data-aiw-akta]");
      if (cekAkta && cekAkta.checked) {
        KOLOM_AKTA.forEach(function (x) {
          n += setelMedan(form.elements["baku_" + x[0] + "_akta_ikrar"], h.akta[x[0]]);
        });
      }
      return n ? "<b>" + n + " isian diisi dari akta.</b> Periksa isian yang berwarna (juga di tab " +
        "<b>Dokumen</b> untuk nomor &amp; PPAIW akta), lalu tekan <b>Simpan</b>." : "";
    };
  }

  /* Baris "Pihak lain" untuk satu orang: yang NIK/namanya sama, atau baris
     kosong, atau baris baru dari template. */
  function barisLain(form, p) {
    var w = form.querySelector('[data-dinamis="lain"]');
    if (!w) return null;
    var semua = Array.prototype.slice.call(w.querySelectorAll(".baris"));
    var nilai = function (b, n) { var x = b.querySelector('[name="' + n + '"]'); return x ? x.value.trim() : ""; };
    var sama = semua.filter(function (b) {
      if (p.nik && nilai(b, "lain_nik") === p.nik) return true;
      return nilai(b, "lain_nama").toLowerCase() === p.nama.toLowerCase();
    })[0] || semua.filter(function (b) { return !nilai(b, "lain_nama"); })[0];
    if (sama) return sama;
    var contoh = w.querySelector("template");
    if (!contoh) return null;
    w.appendChild(document.importNode(contoh.content, true));
    nomori(w);
    return w.lastElementChild;
  }

  /* ---- PBT: isian tab Bidang tanah ---- */
  var LABEL_PBT = [["nomor_pbt", "Nomor PBT"], ["tanggal_pbt", "Tanggal PBT"], ["nib", "NIB"],
                   ["luas_pbt", "Luas (m²)"], ["desa_id", "Desa / Kelurahan"],
                   ["batas_utara", "Batas utara"], ["batas_timur", "Batas timur"],
                   ["batas_selatan", "Batas selatan"], ["batas_barat", "Batas barat"],
                   ["penggunaan_sekarang", "Penggunaan saat ini"]];

  function namaDesa(id) {
    var d = (window.DAFTAR_DESA || []).filter(function (x) { return String(x.id) === String(id); })[0];
    return d ? d.jenis + " " + d.nama : "";
  }

  function pbtPratinjau(h, k) {
    var form = k.form;
    var ada = LABEL_PBT.filter(function (x) { return h.isian[x[0]] != null; });
    var baris = ada.map(function (x) {
      var el = form.elements[x[0]], kini = el ? el.value : "";
      var tampil = x[0] === "desa_id" ? namaDesa(h.isian.desa_id) : h.isian[x[0]];
      var kiniTampil = x[0] === "desa_id" ? namaDesa(kini) : kini;
      var sama = String(kini) === String(h.isian[x[0]]);
      return '<tr><td><input type="checkbox" data-pbt-pakai="' + x[0] + '"' + (sama ? "" : " checked") + "></td>" +
        "<td>" + escOcr(x[1]) + "</td><td><b>" + escOcr(tampil) + "</b></td>" +
        '<td class="petunjuk">' + (kiniTampil ? escOcr(kiniTampil) : "—") + "</td></tr>";
    }).join("");
    k.wadah.innerHTML = daftarIngat(h) + (baris ?
      '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th></th><th>Isian</th>' +
      "<th>Terbaca dari PBT</th><th>Isian sekarang</th></tr></thead><tbody>" + baris + "</tbody></table></div>" +
      '<p class="petunjuk">Yang dicentang menimpa isian sekarang.</p>' +
      '<button type="button" class="btn utama kecil" data-ocr-terapkan>Terapkan ke formulir</button>' : "");
    return function terapkan() {
      var n = 0;
      ada.forEach(function (x) {
        var cek = k.wadah.querySelector('[data-pbt-pakai="' + x[0] + '"]');
        if (!cek || !cek.checked) return;
        if (x[0] === "desa_id") { n += setelDesa(h.isian.kecamatan, h.isian.desa_id); return; }
        n += setelMedan(form.elements[x[0]], h.isian[x[0]]);
      });
      return n ? "<b>" + n + " isian diisi dari PBT.</b> Periksa isian yang berwarna, lalu tekan " +
        "<b>Simpan</b>." : "";
    };
  }

  /* Desa mengikuti kecamatan (pasangWilayah): kecamatannya dulu, baru desanya. */
  function setelDesa(kecId, desaId) {
    var kec = document.getElementById("f_kecamatan"), desa = document.getElementById("f_desa");
    if (!desa || !desaId) return 0;
    if (kec && kecId != null && kec.value !== String(kecId)) {
      kec.value = String(kecId);
      picuOcr(kec, "change");
      kec.classList.add("tersinkron");
    }
    desa.dataset.terpilih = String(desaId);
    return setelMedan(desa, desaId);
  }

  /* ---- Riwayat: butir "-" di poin 3 -> baris Riwayat perolehan (diganti semua) ---- */
  function riwayatPratinjau(h, k) {
    var butir = h.riwayat || [];
    var baris = butir.map(function (r, i) {
      return '<tr><td><input type="checkbox" checked data-riwayat-pakai="' + i + '"></td>' +
        '<td class="nomor">' + (i + 1) + "</td><td>" + escOcr(r) + "</td></tr>";
    }).join("");
    k.wadah.innerHTML = daftarIngat(h) + (baris ?
      '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th></th><th>No</th>' +
      "<th>Riwayat terbaca</th></tr></thead><tbody>" + baris + "</tbody></table></div>" +
      '<p class="petunjuk">Yang dicentang <b>mengganti semua</b> baris Riwayat perolehan sekarang.</p>' +
      '<button type="button" class="btn utama kecil" data-ocr-terapkan>Terapkan ke formulir</button>' : "");
    return function terapkan() {
      var w = k.form.querySelector('[data-dinamis="riwayat"]');
      var contoh = w && w.querySelector("template");
      var pakai = butir.filter(function (r, i) {
        var cek = k.wadah.querySelector('[data-riwayat-pakai="' + i + '"]');
        return cek && cek.checked;
      });
      if (!contoh || !pakai.length) return "";
      w.querySelectorAll(".baris").forEach(function (b) { b.remove(); });
      pakai.forEach(function (r) {
        w.appendChild(document.importNode(contoh.content, true));
        var t = w.lastElementChild.querySelector('[name="riwayat_uraian"]');
        if (t) { t.value = r; t.classList.add("tersinkron"); }
      });
      nomori(w);
      return "<b>" + pakai.length + " baris riwayat diisi.</b> Periksa isinya, lalu tekan <b>Simpan</b>.";
    };
  }

  var OLAH_OCR = { aiw: aiwPratinjau, pbt: pbtPratinjau, riwayat: riwayatPratinjau };

  function pasangOcr() {
    document.querySelectorAll("[data-ocr]").forEach(function (kartu) {
      var jenis = kartu.dataset.ocr, olah = OLAH_OCR[jenis];
      var form = kartu.closest("form");
      var masukan = kartu.querySelector("[data-ocr-berkas]");
      var halaman = kartu.querySelector("[data-ocr-halaman]");
      var tombol = kartu.querySelector("[data-ocr-baca]");
      var wadah = kartu.querySelector("[data-ocr-hasil]");
      if (!olah || !form || !masukan || !tombol || !wadah) return;

      /* kartu AIW hanya untuk berkas wakaf, mengikuti pilihan jenis hak */
      if (kartu.hasAttribute("data-hanya-wakaf")) {
        var cekJenis = function () {
          var r = form.elements.jenis_hak_rekomendasi, m = form.elements.jenis_hak_dimohon;
          if (!r && !m) return;
          kartu.hidden = ((r && r.value) || (m && m.value)) !== "WAKAF";
        };
        ["jenis_hak_rekomendasi", "jenis_hak_dimohon"].forEach(function (n) {
          var el = form.elements[n];
          if (el && el.addEventListener) el.addEventListener("change", cekJenis);
        });
        cekJenis();
      }

      function pesan(kelas, html) {
        wadah.innerHTML = '<div class="pesan ' + kelas + '" style="margin:0"><div>' + html + "</div></div>";
      }

      function urai(teks) {
        var data = new FormData();
        data.set("teks", teks);
        if (form.elements._csrf) data.set("_csrf", form.elements._csrf.value);
        return fetch("/berkas/" + jenis + "/urai", {
          method: "POST", body: data, credentials: "same-origin",
          headers: { Accept: "application/json" }
        }).then(function (r) {
          if (r.status === 401) throw new Error("Sesi habis — muat ulang halaman lalu masuk lagi.");
          return r.json().catch(function () { throw new Error("Jawaban server tidak terbaca."); });
        }).then(function (j) {
          if (j.galat) throw new Error(j.galat);
          return j;
        });
      }

      function tampilkan(h) {
        var terapkan = olah(h, { form: form, wadah: wadah });
        var t = wadah.querySelector("[data-ocr-terapkan]");
        if (!t) return;
        t.addEventListener("click", function () {
          var hasil = terapkan();
          picuOcr(form, "change");             // supaya penjaga "belum disimpan" tahu
          pesan(hasil ? "baik" : "ingat",
                hasil || "Tidak ada isian yang berubah — formulirnya sudah sama dengan dokumen.");
        });
      }

      tombol.addEventListener("click", function () {
        var berkas = masukan.files && masukan.files[0];
        if (!berkas) { masukan.focus(); return; }
        tombol.disabled = true;
        tombol.classList.add("sibuk");
        pesan("", "Membuka berkas…");
        bacaDokumen(berkas, parseInt(halaman && halaman.value, 10), pesan)
          .then(function (teks) { pesan("", "Mengurai isi dokumen…"); return urai(teks); })
          .then(tampilkan)
          .catch(function (ex) { pesan("galat", escOcr(ex.message || ex)); })
          .then(function () { tombol.disabled = false; tombol.classList.remove("sibuk"); });
      });

      /* Kartu yang punya kotak tempel: tulisannya langsung diurai, tanpa OCR. */
      var kotak = kartu.querySelector("[data-ocr-teks]");
      var tombolTeks = kartu.querySelector("[data-ocr-baca-teks]");
      if (kotak && tombolTeks) {
        tombolTeks.addEventListener("click", function () {
          var teks = kotak.value.trim();
          if (!teks) { kotak.focus(); return; }
          tombolTeks.disabled = true;
          pesan("", "Mengurai tulisan…");
          urai(teks)
            .then(tampilkan)
            .catch(function (ex) { pesan("galat", escOcr(ex.message || ex)); })
            .then(function () { tombolTeks.disabled = false; });
        });
      }
    });
  }

  /* ------------- rapikan spasi: tab Riwayat dan tab Dokumen ------------- */
  /* Kartu [data-redaksi] (web._kartu_redaksi). Server hanya merapikan teksnya;
     yang dicentang diisikan ke formulir, penyimpanannya lewat Simpan biasa. */
  var ISIAN_REDAKSI = {
    riwayat: '[name="riwayat_uraian"], [name="riwayat_bukti"]',
    dokumen: 'textarea[name^="baku_"], [name="dokumen_uraian"]'
  };

  /* Isian formulir yang menunjukkan nama orang dan tempat, termasuk yang belum
     disimpan; dipakai server untuk menyamarkannya (berkas/samaran.py). */
  var PENGENAL_REDAKSI = {
    nama: ["penerima_nama", "kuasa_nama", "lain_nama", "bh_wakil_nama", "bh_notaris",
      "bh_akta_ubah_notaris", "bh_csr_notaris", "pendapat_nama", "sk_pejabat_nama"],
    lain: ["penerima_alamat", "penerima_ttl", "lain_alamat", "lain_ttl", "bh_kedudukan",
      "bh_notaris_kota", "bh_akta_ubah_notaris_kota", "bh_csr_notaris_kota",
      "batas_utara", "batas_timur", "batas_selatan", "batas_barat", "jalan"],
    awalanNama: "baku_pejabat_", awalanLain: "baku_wilayah_pejabat_"
  };

  function tandaiSpasi(teks) {
    /* Teks lama dengan spasi yang akan dibuang diberi <mark>. */
    var pola = /[^\S\n]{2,}|^[^\S\n]+|[^\S\n]+$|[^\S\n]+(?=[,.;:)])/gm;
    var hasil = "", akhir = 0;
    teks.replace(pola, function (cocok, letak) {
      hasil += escOcr(teks.slice(akhir, letak)) + "<mark>" + cocok + "</mark>";
      akhir = letak + cocok.length;
      return cocok;
    });
    return hasil + escOcr(teks.slice(akhir));
  }

  function tandaiBeda(a, b) {
    /* Kata yang berbeda antara dua teks diberi <mark>: [html lama, html baru]. */
    var x = a.split(/(\s+)/), y = b.split(/(\s+)/), i, j, t = [];
    /* awal dan akhir yang sama tidak perlu dibandingkan */
    var p = 0, q = 0, sama = Math.min(x.length, y.length);
    while (p < sama && x[p] === y[p]) p++;
    while (q < sama - p && x[x.length - 1 - q] === y[y.length - 1 - q]) q++;
    var depan = escOcr(x.slice(0, p).join("")), belakang = escOcr(q ? x.slice(-q).join("") : "");
    x = x.slice(p, x.length - q);
    y = y.slice(p, y.length - q);
    if (x.length * y.length > 1e6) {      // terlalu panjang: tandai seluruh bagian yang berubah
      return [x, y].map(function (z) { return depan + "<mark>" + escOcr(z.join("")) + "</mark>" + belakang; });
    }
    for (i = x.length; i >= 0; i--) {
      t[i] = [];
      for (j = y.length; j >= 0; j--) {
        t[i][j] = i === x.length || j === y.length ? 0 :
          x[i] === y[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
      }
    }
    function tanda(s) { return s ? "<mark>" + escOcr(s) + "</mark>" : ""; }
    var lama = "", baru = "";
    i = j = 0;
    while (i < x.length || j < y.length) {
      if (i < x.length && j < y.length && x[i] === y[j]) { lama += escOcr(x[i++]); baru += escOcr(y[j++]); }
      else if (j >= y.length || (i < x.length && t[i + 1][j] >= t[i][j + 1])) lama += tanda(x[i++]);
      else baru += tanda(y[j++]);
    }
    return [depan + lama + belakang, depan + baru + belakang];
  }

  var KET_REDAKSI = {
    besar: "Perubahan besar, periksa dulu",
    tolak: "Saran AI ditolak otomatis, hanya spasinya yang dirapikan"
  };

  function pasangRedaksi() {
    document.querySelectorAll("[data-redaksi]").forEach(function (kartu) {
      var form = kartu.closest("form");
      var tombol = kartu.querySelector("[data-redaksi-periksa]");
      var wadah = kartu.querySelector("[data-redaksi-hasil]");
      var pemilih = ISIAN_REDAKSI[kartu.dataset.redaksi];
      if (!form || !tombol || !wadah || !pemilih) return;

      function pesan(kelas, html) {
        wadah.innerHTML = '<div class="pesan ' + kelas + '" style="margin:0"><div>' + html + "</div></div>";
      }

      function terapkan(ubah) {
        var terisi = 0, lewat = 0;
        ubah.forEach(function (u, i) {
          var cek = wadah.querySelector('[data-redaksi-pakai="' + i + '"]');
          if (!cek || !cek.checked) return;
          if (!form.contains(u.el) || u.el.value !== u.lama) { lewat++; return; }
          u.el.value = u.baru;
          u.el.classList.add("tersinkron");
          picuOcr(u.el, "input");
          picuOcr(u.el, "change");
          terisi++;
        });
        pesan(terisi ? "baik" : "ingat",
          (terisi ? "<b>" + terisi + " isian diubah.</b> Periksa isinya, lalu tekan <b>Simpan</b>." :
            "Tidak ada isian yang diubah.") +
          (lewat ? " " + lewat + " isian dilewati karena berubah sejak diperiksa." : ""));
      }

      /* ubah: {el, lama, baru, status}; status hanya ada pada usulan AI */
      function tampilkan(ubah, kosong) {
        if (!ubah.length) { pesan("baik", kosong); return; }
        wadah.innerHTML = '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th></th>' +
          "<th>No</th><th>Lama</th><th>Baru</th></tr></thead><tbody>" + ubah.map(function (u, i) {
            var beda = u.status ? tandaiBeda(u.lama, u.baru) : [tandaiSpasi(u.lama), escOcr(u.baru)];
            var ket = KET_REDAKSI[u.status];
            return "<tr" + (ket ? ' class="bentrok"' : "") + '><td><input type="checkbox"' +
              (u.status === "besar" ? "" : " checked") + ' data-redaksi-pakai="' + i +
              '" aria-label="Pakai perubahan ' + (i + 1) + '"></td><td class="nomor">' + (i + 1) +
              '</td><td class="redaksi-teks">' + beda[0] + '</td><td class="redaksi-teks">' + beda[1] +
              (ket ? '<div class="petunjuk">' + ket + "</div>" : "") + "</td></tr>";
          }).join("") + "</tbody></table></div>" +
          '<button type="button" class="btn utama kecil" data-redaksi-terapkan>Terapkan yang dicentang</button> ' +
          '<button type="button" class="btn kecil" data-redaksi-batal>Batal</button>';
        wadah.querySelector("[data-redaksi-terapkan]").addEventListener("click", function () { terapkan(ubah); });
        wadah.querySelector("[data-redaksi-batal]").addEventListener("click", function () { wadah.innerHTML = ""; });
      }

      function kumpulkan() {
        return Array.prototype.map.call(form.querySelectorAll(pemilih), function (el) {
          return { el: el, lama: el.value };
        });
      }

      function minta(alamat, isian, tambah) {
        var data = new FormData();
        isian.forEach(function (x) { data.append("isian", x.lama); });
        if (form.elements._csrf) data.set("_csrf", form.elements._csrf.value);
        if (tambah) tambah(data);
        return fetch("/berkas/redaksi/" + alamat, {
          method: "POST", body: data, credentials: "same-origin",
          headers: { Accept: "application/json" }
        }).then(function (r) {
          /* sesi habis dialihkan ke /masuk (303), token basi dijawab 400 */
          if (r.redirected || r.status === 401 || r.status === 400) throw new Error("Sesi habis — muat ulang halaman lalu masuk lagi.");
          return r.json().catch(function () { throw new Error("Jawaban server tidak terbaca."); });
        }).then(function (j) {
          if (j.galat) throw new Error(j.galat);
          return j;
        });
      }

      /* Nomor permintaan terakhir: jawaban yang datang terlambat diabaikan. */
      var giliran = 0;

      function jalankan(alamat, isian, tambah, selesai, gagal) {
        var ini = ++giliran;
        return minta(alamat, isian, tambah).then(function (j) {
          if (ini === giliran) selesai(j);
        }).catch(function (ex) {
          if (ini !== giliran) return;
          pesan("galat", escOcr(ex.message || ex));
          if (gagal) gagal(ex);
        });
      }

      function susunUbah(isian, daftar, kunci) {
        var ubah = [];
        daftar.forEach(function (h) {
          var x = isian[h.nomor];
          if (x && h[kunci] !== x.lama) ubah.push({ el: x.el, lama: x.lama, baru: h[kunci], status: h.status });
        });
        return ubah;
      }

      tombol.addEventListener("click", function () {
        var isian = kumpulkan();
        tombol.disabled = true;
        pesan("", "Memeriksa spasi…");
        jalankan("siapkan", isian, null, function (j) {
          tampilkan(susunUbah(isian, j.isian, "rapi"), "Spasinya sudah rapi.");
        }).then(function () { tombol.disabled = false; });
      });

      /* ---- pratinjau teks tersamar, lalu pengirimannya ke AI ---- */
      var tombolAi = kartu.querySelector("[data-redaksi-samar]");
      if (!tombolAi) return;
      var buka = {}, tutup = {};          // kunci berawalan ":" supaya kata apa pun aman

      function tambahPengenal(data) {
        data.set("samar", "1");
        ["nama", "lain"].forEach(function (jenis) {
          var awalan = jenis === "nama" ? PENGENAL_REDAKSI.awalanNama : PENGENAL_REDAKSI.awalanLain;
          var pilih = PENGENAL_REDAKSI[jenis].map(function (n) { return '[name="' + n + '"]'; })
            .concat('[name^="' + awalan + '"]').join(", ");
          form.querySelectorAll(pilih).forEach(function (el) {
            if (el.value.trim()) data.append("kenal_" + jenis, el.value);
          });
        });
        Object.keys(buka).forEach(function (k) { data.append("buka", k.slice(1)); });
        Object.keys(tutup).forEach(function (k) { data.append("tutup", k.slice(1)); });
      }

      function potongHtml(b) {
        if (b.kode && b.kunci) return '<span class="samar-kunci" title="' + escOcr(b.asli) + '">' + escOcr(b.kode) + "</span>";
        if (b.kode) return '<button type="button" class="samar-kode" data-samar-buka="' + escOcr(b.asli) +
          '" title="' + escOcr(b.asli) + ' — klik untuk membuka">' + escOcr(b.kode) + "</button>";
        if (b.asing) return '<button type="button" class="samar-asing" data-samar-tutup="' + escOcr(b.teks) +
          '" title="Tidak dikenal — klik untuk menyamarkan">' + escOcr(b.teks) + "</button>";
        /* kata umum pun bisa diklik: nama orang kadang sama dengan kata biasa */
        return b.teks.split(/([^\s\d.,;:()\[\]"'’\/-]+)/).map(function (t, i) {
          return i % 2 ? '<span data-samar-tutup="' + escOcr(t) + '">' + escOcr(t) + "</span>" : escOcr(t);
        }).join("");
      }

      function tampilkanSamar(j) {
        var baris = j.isian.filter(function (h) { return h.rapi; }).map(function (h, i) {
          return '<tr><td class="nomor">' + (i + 1) + '</td><td class="redaksi-teks">' +
            h.bagian.map(potongHtml).join("") + "</td></tr>";
        }).join("");
        if (!baris) { pesan("ingat", "Belum ada isian yang bisa diperiksa."); return; }
        wadah.innerHTML = '<p class="petunjuk"><b>Teks inilah yang akan dikirim ke AI. Belum ada yang dikirim.</b> ' +
          "Kata berwarna perlu dilihat: klik bila itu nama orang atau tempat. Kata lain juga bisa diklik. Kode bergaris bawah bisa diklik " +
          "untuk membukanya, misalnya bila ternyata salah ketik.</p>" +
          '<div class="tabel-bungkus"><table class="ocr-pratinjau"><tbody>' + baris + "</tbody></table></div>" +
          '<button type="button" class="btn utama kecil" data-redaksi-kirim>Kirim ke AI</button> ' +
          '<button type="button" class="btn kecil" data-redaksi-batal>Batal</button>';
        wadah.querySelector("[data-redaksi-kirim]").addEventListener("click", function () { kirimAi(j.tanda); });
        wadah.querySelector("[data-redaksi-batal]").addEventListener("click", function () {
          giliran++;
          wadah.innerHTML = "";
        });
      }

      function mintaSamar(sesudah) {
        return jalankan("siapkan", kumpulkan(), tambahPengenal, function (j) {
          tampilkanSamar(j);
          if (sesudah) wadah.insertAdjacentHTML("afterbegin", '<div class="pesan ingat"><div>' + escOcr(sesudah) + "</div></div>");
        });
      }

      function kirimAi(tanda) {
        var isian = kumpulkan(), gagal = "";
        tombol.disabled = tombolAi.disabled = true;
        pesan("", "Haiku sedang memeriksa…");
        jalankan("periksa", isian, function (data) {
          tambahPengenal(data);
          data.set("tanda", tanda);
        }, function (j) {
          var ubah = susunUbah(isian, j.isian, "baru");
          /* saran yang ditolak tanpa beda spasi tidak punya baris di tabel */
          var ditolak = j.isian.filter(function (h) { return h.status === "tolak"; }).length -
            ubah.filter(function (u) { return u.status === "tolak"; }).length;
          var ket = ditolak ? ditolak + " saran AI ditolak otomatis karena mengubah nama, nomor, atau tanggal. Isiannya tetap. " : "";
          if (j.hemat) ket += j.hemat + " isian sudah pernah diperiksa, jadi tidak dikirim lagi ke AI.";
          tampilkan(ubah, (ditolak ? "" : "Tidak ada yang perlu diperbaiki. ") + ket);
          if (ket && ubah.length) wadah.insertAdjacentHTML("afterbegin", '<p class="petunjuk">' + ket + "</p>");
        }, function (ex) {
          /* pratinjau dibuat ulang supaya kata yang ditutup petugas tetap tertutup */
          gagal = ex.message || String(ex);
        }).then(function () {
          tombol.disabled = tombolAi.disabled = false;
          if (gagal) mintaSamar(gagal);
        });
      }

      wadah.addEventListener("click", function (ev) {
        var b = ev.target.closest("[data-samar-buka], [data-samar-tutup]");
        if (!b) return;
        var membuka = b.hasAttribute("data-samar-buka");
        var kunci = ":" + (membuka ? b.dataset.samarBuka : b.dataset.samarTutup).toLowerCase();
        var asal = membuka ? tutup : buka, tujuan = membuka ? buka : tutup;
        /* batalkan pilihan sebelumnya dulu; kalau tidak ada, catat yang baru */
        if (asal[kunci]) delete asal[kunci]; else tujuan[kunci] = true;
        mintaSamar();
      });

      tombolAi.addEventListener("click", function () {
        buka = {};          // yang ditutup petugas tetap tertutup
        tombolAi.disabled = true;
        pesan("", "Menyamarkan data…");
        mintaSamar().then(function () { tombolAi.disabled = false; });
      });
    });
  }

  /* ------------- unggah dokumen: pilah, verifikasi jenis, validasi data ------------- */
  /* Kartu [data-unggah] (web._panel_unggah). Tiga layar dalam satu kartu:
       1. ringkasan  — tiap file dikirim ke /unggah, server membaca & memilah
       2. verifikasi — "Apakah ini KTP?" satu dokumen per layar
       3. validasi   — usulan isian per dokumen, diterapkan ke formulir
     Tidak ada fetch yang menulis isian berkas; penyimpanan tetap lewat Simpan. */
  var LABEL_ISIAN = { batas_utara: "Batas utara", batas_timur: "Batas timur",
    batas_selatan: "Batas selatan", batas_barat: "Batas barat", luas_surat: "Luas menurut surat (m²)",
    baku_sppf: "Dokumen baku: SPPF" };
  var LABEL_PIHAK = [["nama", "Nama"], ["nik", "NIK"], ["ttl", "Tempat, tanggal lahir"],
    ["jenis_kelamin", "Jenis kelamin"], ["pekerjaan", "Pekerjaan"], ["alamat", "Alamat"]];

  function kolomBanding(kini, baru, kunci) {
    /* Satu baris tabel validasi: kosong -> dicentang; sama -> "sama"; beda -> bentrok. */
    var sama = String(kini || "").trim().toLowerCase() === String(baru || "").trim().toLowerCase();
    var cek = sama ? '<span class="petunjuk">sama</span>' :
      '<input type="checkbox" data-pakai="' + escOcr(kunci) + '"' + (kini ? "" : " checked") + ">";
    return { sama: sama, html: '<td>' + cek + "</td>", kelas: (!sama && kini) ? ' class="bentrok"' : "" };
  }

  function tabelBanding(baris) {
    return '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th></th><th>Isian</th>' +
      "<th>Terbaca</th><th>Isian sekarang</th></tr></thead><tbody>" + baris.join("") + "</tbody></table></div>";
  }

  function nilaiForm(form, nama) { var el = form.elements[nama]; return el && el.value != null ? el.value : ""; }

  function semuaPihakForm(form) {
    var hasil = [];
    if (nilaiForm(form, "penerima_nama")) hasil.push({ nama: nilaiForm(form, "penerima_nama"), nik: nilaiForm(form, "penerima_nik") });
    form.querySelectorAll('[data-dinamis="lain"] .baris').forEach(function (b) {
      var n = b.querySelector('[name="lain_nama"]'), k = b.querySelector('[name="lain_nik"]');
      if (n && n.value.trim()) hasil.push({ nama: n.value.trim(), nik: k ? k.value.trim() : "" });
    });
    return hasil;
  }

  function tambahDokumen(form, uraian) {
    var w = form.querySelector('[data-dinamis="dokumen"]');
    if (!w) return 0;
    /* Seluruh formulir: dokumennya bisa saja sudah disisipkan di antara slot baku. */
    var ada = Array.prototype.some.call(form.querySelectorAll('[name="dokumen_uraian"]'), function (t) {
      return t.value.trim().toLowerCase() === uraian.trim().toLowerCase(); });
    if (ada) return 0;
    var contoh = w.querySelector("template");
    if (!contoh) return 0;
    w.insertBefore(document.importNode(contoh.content, true), contoh);
    nomori(w);
    var baris = contoh.previousElementSibling;
    return setelMedan(baris.querySelector('[name="dokumen_uraian"]'), uraian);
  }

  /* Pratinjau umum untuk KTP, KK, SPPF, dan dokumen lain (bentuk Hasil di ekstrak.py). */
  function umumPratinjau(h, k) {
    var form = k.form, w = k.wadah, ingat = (h.peringatan || []).slice();
    var urutan = Object.keys(LABEL_ISIAN);
    var isian = Object.keys(h.isian || {}).filter(function (x) { return form.elements[x]; })
      .sort(function (a, b) { return (urutan.indexOf(a) + 1 || 99) - (urutan.indexOf(b) + 1 || 99); });
    var bagian = [];

    if (isian.length) bagian.push("<div data-tabel-isian></div>");
    function gambarIsian() {
      var t = w.querySelector("[data-tabel-isian]");
      if (!t) return;
      t.innerHTML = tabelBanding(isian.map(function (x) {
        var b = kolomBanding(nilaiForm(form, x), h.isian[x], "isian:" + x);
        return "<tr" + b.kelas + ">" + b.html + "<td>" + escOcr(LABEL_ISIAN[x] || x) + "</td><td><b>" +
          escOcr(h.isian[x]) + '</b></td><td class="petunjuk">' + (escOcr(nilaiForm(form, x)) || "—") + "</td></tr>";
      }));
    }

    /* KTP: satu pihak, tujuannya dipilih petugas. KK: anggota hanya dicocokkan. */
    var ktp = k.jenis === "ktp" && h.pihak && h.pihak[0];
    if (k.jenis === "kk") {
      var ada = semuaPihakForm(form);
      if (ada.length) {
        (h.pihak || []).forEach(function (p) {
          var cocok = ada.some(function (q) {
            return (p.nik && q.nik === p.nik) || q.nama.toLowerCase() === p.nama.toLowerCase(); });
          if (!cocok) ingat.push(p.nama + " (" + p.nik + ") tercantum di KK tetapi tidak ada di daftar pihak.");
        });
      }
    }
    if (ktp) {
      var contohPeran = form.querySelector('[data-dinamis="lain"] template');
      var peran = contohPeran && contohPeran.content.querySelector('[name="lain_peran"]');
      var opsiPeran = peran ? peran.innerHTML : "";
      bagian.push('<div class="grid g2" style="margin:.4rem 0"><div><label>Masukkan ke</label>' +
        '<select data-tujuan><option value="penerima">Penerima hak / pemohon</option>' +
        '<option value="lain">Pihak lain</option></select></div>' +
        (opsiPeran ? '<div data-peran-bungkus><label>Peran pihak lain</label><select data-peran>' + opsiPeran +
          "</select></div>" : "") + "</div><div data-tabel-pihak></div>");
    }
    var dok = h.dokumen || [];
    if (dok.length) {
      bagian.push('<p style="margin:.6rem 0 .3rem"><b>Dokumen tambahan</b></p>' + dok.map(function (d, i) {
        return '<label class="pilihan"><input type="checkbox" data-dok="' + i + '" checked> ' +
          escOcr(d.uraian) + "</label>";
      }).join("<br>"));
    }
    w.innerHTML = daftarIngat({ peringatan: ingat }) + (bagian.length ? bagian.join("") +
      '<p class="petunjuk">Yang dicentang menimpa isian sekarang. Yang berwarna berbeda dengan isian yang sudah ada.</p>' +
      '<button type="button" class="btn utama kecil" data-ocr-terapkan>Terapkan ke formulir</button>' :
      '<p class="petunjuk">Tidak ada isian yang bisa diusulkan dari dokumen ini.</p>');

    var tujuan = w.querySelector("[data-tujuan]"), pilihPeran = w.querySelector("[data-peran]");
    function barisTujuan() {
      if (!tujuan || tujuan.value === "penerima") return null;
      var semua = form.querySelectorAll('[data-dinamis="lain"] .baris');
      return Array.prototype.filter.call(semua, function (b) {
        var n = b.querySelector('[name="lain_nik"]'), m = b.querySelector('[name="lain_nama"]');
        return (ktp.nik && n && n.value.trim() === ktp.nik) ||
          (m && m.value.trim().toLowerCase() === ktp.nama.toLowerCase());
      })[0] || null;
    }
    function gambarPihak() {
      if (!w.querySelector("[data-tabel-pihak]")) return;   // sudah diterapkan
      var lain = tujuan.value === "lain", b = barisTujuan();
      var bungkus = w.querySelector("[data-peran-bungkus]");
      if (bungkus) bungkus.hidden = !lain;
      var kolom = LABEL_PIHAK.filter(function (x) { return !(lain && x[0] === "jenis_kelamin"); });
      w.querySelector("[data-tabel-pihak]").innerHTML = tabelBanding(kolom.map(function (x) {
        var kini = lain ? (b ? (b.querySelector('[name="lain_' + x[0] + '"]') || {}).value || "" : "")
          : nilaiForm(form, "penerima_" + x[0]);
        var c = kolomBanding(kini, ktp[x[0]], "pihak:" + x[0]);
        return ktp[x[0]] ? "<tr" + c.kelas + ">" + c.html + "<td>" + escOcr(x[1]) + "</td><td><b>" +
          escOcr(ktp[x[0]]) + '</b></td><td class="petunjuk">' + (escOcr(kini) || "—") + "</td></tr>" : "";
      }));
    }
    /* Penerima yang sudah berisi orang lain -> usulan pindah ke Pihak lain,
       selama petugas belum memilih tujuannya sendiri. */
    var tujuanDisentuh = false;
    function tujuanBawaan() {
      if (!ktp || tujuanDisentuh) return;
      var nama = nilaiForm(form, "penerima_nama"), nik = nilaiForm(form, "penerima_nik");
      var orangLain = !!nama && (ktp.nik ? nik !== ktp.nik : nama.toLowerCase() !== ktp.nama.toLowerCase());
      tujuan.value = orangLain ? "lain" : "penerima";
    }
    if (ktp) tujuan.addEventListener("change", function () { tujuanDisentuh = true; gambarPihak(); });
    function segarkan() { gambarIsian(); if (ktp) { tujuanBawaan(); gambarPihak(); } }
    segarkan();
    /* Isian sekarang bisa berubah sesudah pratinjau dibuat (diketik petugas, atau
       dokumen lain diterapkan lebih dulu). Tabelnya dihitung ulang supaya kolom
       "Isian sekarang" dan centang bawaannya tidak basi — tanpa ini KTP kedua
       bisa menimpa penerima yang baru diisi KTP pertama. Perubahan di dalam
       pratinjau ini sendiri (mencentang) tidak memicu hitung ulang. */
    form.addEventListener("change", function (ev) {
      if (!w.isConnected || w.contains(ev.target)) return;
      segarkan();
    });

    return function terapkan() {
      var n = 0, dipakai = function (kunci) {
        var c = w.querySelector('[data-pakai="' + kunci + '"]'); return c && c.checked; };
      isian.forEach(function (x) { if (dipakai("isian:" + x)) n += setelMedan(form.elements[x], h.isian[x]); });
      if (ktp) {
        if (tujuan.value === "penerima") {
          if (nilaiForm(form, "penerima_jenis_subjek") === "") n += setelMedan(form.elements.penerima_jenis_subjek, "perorangan");
          LABEL_PIHAK.forEach(function (x) {
            if (dipakai("pihak:" + x[0])) n += setelMedan(form.elements["penerima_" + x[0]], ktp[x[0]]);
          });
        } else {
          var b = barisTujuan() || barisLain(form, { nama: ktp.nama, nik: ktp.nik });
          if (b) {
            if (pilihPeran) n += setelMedan(b.querySelector('[name="lain_peran"]'), pilihPeran.value);
            LABEL_PIHAK.forEach(function (x) {
              if (x[0] !== "jenis_kelamin" && dipakai("pihak:" + x[0]))
                n += setelMedan(b.querySelector('[name="lain_' + x[0] + '"]'), ktp[x[0]]);
            });
          }
        }
      }
      dok.forEach(function (d, i) {
        var c = w.querySelector('[data-dok="' + i + '"]');
        if (c && c.checked) n += tambahDokumen(form, d.uraian);
      });
      return n ? "<b>" + n + " isian diisi.</b> Periksa isian yang berwarna di tab-tab berikutnya, lalu tekan " +
        "<b>Simpan</b>." : "";
    };
  }

  /* ------- Baca dari KTP (kartu Penerima hak dan Pihak lain, web._baca_ktp) ------- */
  /* File KTP dikirim ke /unggah/baca-ktp, yang membacanya lalu membuangnya —
     server tidak menyimpan apa pun. Gambar pratinjau dibuat di browser dari
     file pilihan petugas. Medan pratinjau sengaja tanpa name supaya tidak ikut
     Simpan; yang tersimpan hanya isian kartu yang diisi tombol Masukkan.
     data-baca-ktp="penerima" mengisi kartu Penerima hak (termasuk jenis
     kelamin); "lain" menambah/memperbarui baris Pihak lain (dengan Peran). */
  var KOLOM_KTP = [["nama", "Nama"], ["nik", "NIK"], ["ttl", "Tempat, tanggal lahir"],
                   ["pekerjaan", "Pekerjaan"], ["alamat", "Alamat"]];
  var KOLOM_KTP_PENERIMA = [["nama", "Nama"], ["nik", "NIK"], ["ttl", "Tempat, tanggal lahir"],
                            ["jenis_kelamin", "Jenis kelamin"], ["pekerjaan", "Pekerjaan"],
                            ["alamat", "Alamat"]];

  function pasangBacaKtp() {
    document.querySelectorAll("[data-baca-ktp-kotak]").forEach(pasangSatuBacaKtp);
  }

  function pasangSatuBacaKtp(kotak) {
    var tombol = kotak.querySelector("[data-baca-ktp]");
    var masukan = kotak.querySelector("[data-baca-ktp-file]");
    var isi = kotak.querySelector("[data-baca-ktp-isi]");
    var form = tombol && tombol.closest("form");
    if (!form || !masukan || !isi) return;
    var kePenerima = tombol.getAttribute("data-baca-ktp") === "penerima";
    var urlGambar = null;

    function pesan(kelas, html) {
      isi.innerHTML = html ? '<div class="pesan ' + kelas + '" style="margin:0"><div>' + html + "</div></div>" : "";
    }
    function lepas() {
      // File KTP tidak ditahan halaman lebih lama dari yang perlu.
      if (urlGambar) URL.revokeObjectURL(urlGambar);
      urlGambar = null;
      masukan.value = "";
    }

    tombol.addEventListener("click", function () { masukan.click(); });
    // Pratinjau ada di dalam formulir berkas: Enter di sini berarti Masukkan,
    // bukan menyimpan seluruh berkas tanpa data KTP-nya.
    isi.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" || (ev.target.tagName !== "INPUT" && ev.target.tagName !== "SELECT")) return;
      ev.preventDefault();
      var m = isi.querySelector("[data-ktp-masukkan]");
      if (m) m.click();
    });
    masukan.addEventListener("change", function () {
      var berkas = masukan.files && masukan.files[0];
      if (!berkas) return;
      var data = new FormData();
      data.append("berkas", berkas);
      if (form.elements._csrf) data.append("_csrf", form.elements._csrf.value);
      tombol.disabled = true;
      tombol.classList.add("sibuk");
      pesan("", "Membaca KTP…");
      fetch("/unggah/baca-ktp", { method: "POST", body: data, credentials: "same-origin",
                                  headers: { Accept: "application/json" } })
        .then(function (r) {
          if (r.status === 401) throw new Error("Sesi habis — muat ulang halaman lalu masuk lagi.");
          return r.json().catch(function () {
            throw new Error(r.status === 400 ? "Halaman sudah terlalu lama terbuka — muat ulang lalu coba lagi."
              : "Jawaban server tidak terbaca (" + r.status + ").");
          }).then(function (j) { if (!r.ok || j.galat) throw new Error(j.galat || "Gagal (" + r.status + ")."); return j; });
        })
        .then(function (h) { tampilkan(h, berkas); })
        .catch(function (ex) { lepas(); pesan("galat", escOcr(ex.message || ex)); })
        .then(function () { tombol.disabled = false; tombol.classList.remove("sibuk"); });
    });

    /* Kartu Penerima hak yang sudah berisi orang lain (NIK, atau nama bila NIK
       tak terbaca, berbeda): nama lamanya, supaya petugas tahu ada yang diganti. */
    function penerimaLain(nama, nik) {
      var lama = nilaiForm(form, "penerima_nama").trim(), nikLama = nilaiForm(form, "penerima_nik").trim();
      if (!lama && !nikLama) return "";
      var beda = nik && nikLama ? nik !== nikLama : !!nama && lama.toLowerCase() !== nama.toLowerCase();
      return beda ? (lama || nikLama) : "";
    }

    function medanPratinjau(x, nilai) {
      if (x[0] === "jenis_kelamin") {
        return '<label style="margin-top:.4rem">' + escOcr(x[1]) + '</label><select data-ktp="jenis_kelamin">' +
          ["", "Laki-laki", "Perempuan"].map(function (v) {
            return '<option value="' + v + '"' + (v === (nilai || "") ? " selected" : "") + ">" +
              (v || "- pilih -") + "</option>";
          }).join("") + "</select>";
      }
      return '<label style="margin-top:.4rem">' + escOcr(x[1]) + '</label><input data-ktp="' + x[0] +
        '" value="' + escOcr(nilai) + '">';
    }

    function tampilkan(h, berkas) {
      if (urlGambar) URL.revokeObjectURL(urlGambar);
      urlGambar = /^image\//.test(berkas.type) ? URL.createObjectURL(berkas) : null;
      var contoh = kePenerima ? null : form.querySelector('[data-dinamis="lain"] template');
      var peran = contoh && contoh.content.querySelector('[name="lain_peran"]');
      var kolom = kePenerima ? KOLOM_KTP_PENERIMA : KOLOM_KTP;
      var p = h.pihak || {};
      isi.innerHTML = '<div class="unggah-verifikasi">' +
        (urlGambar ? '<div class="unggah-gambar"><img alt="KTP yang dibaca" src="' + urlGambar + '"></div>' : "") +
        "<div>" + daftarIngat(h) + '<div data-ktp-ganti></div>' +
        (peran ? '<label>Peran</label><select data-ktp-peran>' + peran.innerHTML + "</select>" : "") +
        kolom.map(function (x) { return medanPratinjau(x, p[x[0]]); }).join("") +
        '<p class="petunjuk">Periksa dan betulkan bila ada yang salah baca.</p>' +
        '<button type="button" class="btn utama kecil" data-ktp-masukkan>Masukkan</button> ' +
        '<button type="button" class="btn kecil" data-ktp-batal>Batal</button></div></div>';
      var ambil = function (k) { return isi.querySelector('[data-ktp="' + k + '"]').value.trim(); };
      // Peringatan penggantian ikut nama/NIK di pratinjau yang sedang dibetulkan.
      function segarkanGanti() {
        var w = isi.querySelector("[data-ktp-ganti]");
        if (!w || !kePenerima) return;
        var lama = penerimaLain(ambil("nama"), ambil("nik"));
        w.innerHTML = lama ? '<div class="pesan ingat" style="margin:0 0 .6rem"><div>Kartu Penerima hak sudah ' +
          "berisi <b>" + escOcr(lama) + "</b>. Masukkan akan <b>menggantikannya</b>; bila orang itu juga " +
          "pihak dalam berkas ini, pindahkan dulu ke Pihak lain.</div></div>" : "";
      }
      segarkanGanti();
      isi.querySelectorAll('[data-ktp="nama"], [data-ktp="nik"]').forEach(function (el) {
        el.addEventListener("input", segarkanGanti);
      });
      isi.querySelector("[data-ktp-batal]").addEventListener("click", function () { lepas(); pesan("", ""); });
      isi.querySelector("[data-ktp-masukkan]").addEventListener("click", function () {
        var nama = ambil("nama"), nik = ambil("nik");
        if (!nama && !nik) { isi.querySelector('[data-ktp="nama"]').focus(); return; }
        var fokus;
        if (kePenerima) {
          // Orang lain menggantikan: isian lamanya yang tidak ada di KTP ikut
          // dikosongkan, supaya pekerjaan/alamat orang lama tidak tertinggal.
          var ganti = !!penerimaLain(nama, nik);
          if (nilaiForm(form, "penerima_jenis_subjek") === "") setelMedan(form.elements.penerima_jenis_subjek, "perorangan");
          kolom.forEach(function (x) {
            var el = form.elements["penerima_" + x[0]], v = ambil(x[0]);
            if (!v && ganti && el && !el.disabled && el.value) {
              el.value = "";
              el.classList.add("tersinkron");
              picuOcr(el, "input");
              picuOcr(el, "change");
            } else {
              setelMedan(el, v);
            }
          });
          fokus = form.elements.penerima_nama;
        } else {
          var b = barisLain(form, { nama: nama, nik: nik });
          if (!b) return;
          var pilihPeran = isi.querySelector("[data-ktp-peran]");
          if (pilihPeran) setelMedan(b.querySelector('[name="lain_peran"]'), pilihPeran.value);
          kolom.forEach(function (x) { setelMedan(b.querySelector('[name="lain_' + x[0] + '"]'), ambil(x[0])); });
          fokus = b.querySelector('[name="lain_nama"]');
        }
        lepas();
        pesan("baik", "Data KTP dimasukkan ke " + (kePenerima ? "Penerima hak" : "Pihak lain") +
          ". Tekan <b>Simpan</b> untuk menyimpan.");
        if (fokus && fokus.focus) fokus.focus();
      });
    }
  }

  function pasangUnggah() {
    document.querySelectorAll("[data-unggah]").forEach(function (kartu) {
      var form = kartu.closest("form");
      var masukan = kartu.querySelector("[data-unggah-berkas]");
      var tombol = kartu.querySelector("[data-unggah-baca]");
      var isi = kartu.querySelector("[data-unggah-isi]");
      if (!form || !masukan || !tombol || !isi) return;
      var JENIS = {};
      try { JENIS = JSON.parse(kartu.dataset.jenis || "{}"); } catch (ex) { /* biarkan kosong */ }
      var dokumen = [], galat = [], posisi = 0;

      function minta(url, data) {
        var opsi = { credentials: "same-origin", headers: { Accept: "application/json" } };
        if (data) {
          if (form.elements._csrf) data.set("_csrf", form.elements._csrf.value);
          opsi.method = "POST";
          opsi.body = data;
        }
        return fetch(url, opsi).then(function (r) {
          if (r.status === 401) throw new Error("Sesi habis — muat ulang halaman lalu masuk lagi.");
          return r.json().catch(function () {
            throw new Error(r.status === 400 ? "Halaman sudah terlalu lama terbuka — muat ulang lalu coba lagi."
              : "Jawaban server tidak terbaca (" + r.status + ").");
          }).then(function (j) { if (!r.ok || j.galat) throw new Error(j.galat || "Gagal (" + r.status + ")."); return j; });
        });
      }

      function pesan(kelas, html) {
        isi.innerHTML = '<div class="pesan ' + kelas + '" style="margin:0"><div>' + html + "</div></div>";
      }

      function halTeks(d) {
        return d.hal_awal === d.hal_akhir ? "hal. " + d.hal_awal : "hal. " + d.hal_awal + "–" + d.hal_akhir;
      }

      /* ---- layar 1: ringkasan ---- */
      function ringkasan() {
        var baris = dokumen.map(function (d) {
          var yakin = d.jenis_tebakan === "tidak_terbaca" ? '<span class="cap merah">tidak terbaca</span>'
            : d.yakin >= 0.6 ? '<span class="cap hijau">✓ yakin</span>' : '<span class="cap kuning">? kurang yakin</span>';
          var status = d.status === "pasti" ? "✓ " + escOcr(JENIS[d.jenis] || d.jenis)
            : d.status === "diabaikan" ? "diabaikan" : "";
          return "<tr><td>" + escOcr(d.nama) + (d.kembar ? ' <span class="cap abu">sudah pernah diunggah</span>' : "") +
            "</td><td>" + halTeks(d) + "</td><td>" + escOcr(d.label) + "</td><td>" + yakin + "</td><td>" + status + "</td></tr>";
        }).join("");
        var salah = galat.map(function (g) { return "<li>" + escOcr(g) + "</li>"; }).join("");
        isi.innerHTML = (salah ? '<div class="pesan galat" style="margin:0 0 .6rem"><ul style="margin:0 0 0 1.1rem">' + salah + "</ul></div>" : "") +
          (baris ? '<div class="tabel-bungkus"><table class="ocr-pratinjau"><thead><tr><th>File</th><th>Halaman</th>' +
            "<th>Jenis tebakan</th><th></th><th>Dipastikan</th></tr></thead><tbody>" + baris + "</tbody></table></div>" +
            '<button type="button" class="btn utama kecil" data-mulai-verifikasi>Mulai verifikasi</button>' : "");
        var mulai = isi.querySelector("[data-mulai-verifikasi]");
        if (mulai) mulai.addEventListener("click", function () { posisi = 0; verifikasi(); });
      }

      /* ---- layar 2: verifikasi jenis ---- */
      function opsiJenis(pilih) {
        return '<option value="">— pilih jenis —</option>' + Object.keys(JENIS).map(function (k) {
          return '<option value="' + k + '"' + (k === pilih ? " selected" : "") + ">" + escOcr(JENIS[k]) + "</option>";
        }).join("");
      }

      function verifikasi() {
        var d = dokumen[posisi];
        if (!d) return validasi();
        var terbaca = d.jenis_tebakan !== "tidak_terbaca";
        isi.innerHTML = '<div class="unggah-verifikasi">' +
          '<div class="unggah-gambar"><img alt="Halaman ' + d.hal_awal + " " + escOcr(d.nama) + '" src="/unggah/dok/' +
            d.id + "/gambar?hal=" + d.hal_awal + '"></div>' +
          '<div><p class="petunjuk" style="margin-top:0">Dokumen ' + (posisi + 1) + " dari " + dokumen.length +
            " · " + escOcr(d.nama) + " · " + halTeks(d) + "</p>" +
          (terbaca ? '<p class="unggah-tanya">Apakah ini <b>' + escOcr(d.label) + "</b>?</p>" +
            '<div class="aksi-baris" data-tanya><button type="button" class="btn utama" data-ya>Ya</button>' +
            '<button type="button" class="btn" data-bukan>Bukan</button></div>'
            : '<p class="unggah-tanya">Halaman ini <b>tidak terbaca</b>. Dokumen apa ini?</p>') +
          '<div data-pilih' + (terbaca ? " hidden" : "") + '><label>Ini adalah:</label>' +
            '<div class="aksi-baris"><select data-jenis-pilih>' + opsiJenis(terbaca ? "" : "lainnya") + "</select>" +
            '<button type="button" class="btn utama" data-pakai-jenis>Pakai jenis ini</button>' +
            '<button type="button" class="btn sunyi" data-abaikan>Abaikan</button></div></div>' +
          '<div class="aksi-baris" style="margin-top:1rem">' +
            (posisi ? '<button type="button" class="btn kecil" data-mundur>&larr; Sebelumnya</button>' : "") +
            '<button type="button" class="btn kecil sunyi" data-ke-ringkasan>Ringkasan</button></div>' +
          '<div data-pesan-verifikasi></div></div></div>';

        function jawab(jenis, status) {
          var data = new FormData();
          data.set("jenis", jenis || "");
          data.set("status", status);
          minta("/unggah/dok/" + d.id + "/jenis", data).then(function () {
            d.status = status;
            d.jenis = status === "pasti" ? jenis : null;
            posisi += 1;
            verifikasi();
          }).catch(function (ex) {
            isi.querySelector("[data-pesan-verifikasi]").innerHTML =
              '<div class="pesan galat">' + escOcr(ex.message || ex) + "</div>";
          });
        }
        var q = function (s) { return isi.querySelector(s); };
        if (q("[data-ya]")) q("[data-ya]").addEventListener("click", function () { jawab(d.jenis_tebakan, "pasti"); });
        if (q("[data-bukan]")) q("[data-bukan]").addEventListener("click", function () {
          q("[data-tanya]").hidden = true;
          q("[data-pilih]").hidden = false;
          q("[data-jenis-pilih]").focus();
        });
        q("[data-pakai-jenis]").addEventListener("click", function () {
          var pilih = q("[data-jenis-pilih]");
          if (!pilih.value) { pilih.focus(); return; }
          jawab(pilih.value, "pasti");
        });
        q("[data-abaikan]").addEventListener("click", function () { jawab("", "diabaikan"); });
        if (q("[data-mundur]")) q("[data-mundur]").addEventListener("click", function () { posisi -= 1; verifikasi(); });
        q("[data-ke-ringkasan]").addEventListener("click", ringkasan);
      }

      /* ---- layar 3: validasi data ---- */
      function validasi() {
        var pasti = dokumen.filter(function (d) { return d.status === "pasti" && !d.diekstrak; });
        if (!pasti.length) {
          ringkasan();
          isi.insertAdjacentHTML("afterbegin", '<div class="pesan ingat" style="margin:0 0 .6rem"><div>' +
            "Tidak ada dokumen baru untuk diekstrak.</div></div>");
          return;
        }
        isi.innerHTML = '<p class="petunjuk" style="margin-top:0">Periksa usulan tiap dokumen, terapkan yang benar, ' +
          "lalu tekan <b>Simpan</b>. Yang tidak diterapkan tidak ikut tersimpan.</p>" + pasti.map(function (d) {
            return '<div class="unggah-validasi" data-dok-id="' + d.id + '"><h3>' + escOcr(JENIS[d.jenis] || d.jenis) +
              ' <span class="petunjuk">' + escOcr(d.nama) + " · " + halTeks(d) + "</span></h3>" +
              '<div data-wadah><div class="pesan"><div>Mengekstrak…</div></div></div></div>';
          }).join("") + '<button type="button" class="btn kecil sunyi" data-ke-ringkasan>Kembali ke ringkasan</button>';
        isi.querySelector("[data-ke-ringkasan]").addEventListener("click", ringkasan);
        pasti.reduce(function (rantai, d) {
          return rantai.then(function () {
            var wadah = isi.querySelector('[data-dok-id="' + d.id + '"] [data-wadah]');
            return minta("/unggah/dok/" + d.id + "/ekstrak").then(function (j) {
              d.diekstrak = true;
              var olah = OLAH_OCR[j.jenis] || umumPratinjau;
              var terapkan = olah(j.hasil, { form: form, wadah: wadah, jenis: j.jenis });
              var t = wadah.querySelector("[data-ocr-terapkan]");
              if (t) t.addEventListener("click", function () {
                var hasil = terapkan();
                picuOcr(form, "change");
                wadah.innerHTML = '<div class="pesan ' + (hasil ? "baik" : "ingat") + '" style="margin:0"><div>' +
                  (hasil || "Tidak ada isian yang berubah — formulirnya sudah sama dengan dokumen.") + "</div></div>";
              });
            }).catch(function (ex) {
              wadah.innerHTML = '<div class="pesan galat" style="margin:0"><div>' + escOcr(ex.message || ex) + "</div></div>";
            });
          });
        }, Promise.resolve());
      }

      tombol.addEventListener("click", function () {
        var berkas = Array.prototype.slice.call(masukan.files || []);
        if (!berkas.length) { masukan.focus(); return; }
        tombol.disabled = true;
        tombol.classList.add("sibuk");
        galat = [];
        berkas.reduce(function (rantai, f, i) {
          return rantai.then(function () {
            pesan("", "Membaca file " + (i + 1) + " dari " + berkas.length + ": <b>" + escOcr(f.name) +
              "</b>… hasil scan bisa beberapa detik per halaman.");
            var data = new FormData();
            data.set("berkas", f, f.name);
            if (kartu.dataset.berkasId) data.set("berkas_id", kartu.dataset.berkasId);
            else data.set("titipan", kartu.dataset.titipan || "");
            return minta("/unggah", data).then(function (j) {
              j.dokumen.forEach(function (d) {
                dokumen.push(Object.assign(d, { nama: j.nama_asli, kembar: j.kembar, status: "baru" }));
              });
            }).catch(function (ex) {
              var m = String(ex.message || ex);
              galat.push(m.indexOf(f.name) === 0 ? m : f.name + ": " + m);
            });
          });
        }, Promise.resolve()).then(function () {
          tombol.disabled = false;
          tombol.classList.remove("sibuk");
          masukan.value = "";
          ringkasan();
        });
      });
    });
  }

  /* Pada formulir bertanda data-jaga-ubah: meninggalkan halaman sesudah
     mengubah sesuatu memunculkan pertanyaan bawaan peramban. Menyimpan
     (mengirim formulirnya) tentu tidak ditanya. */
  /* ------------- salin isian kartu dari berkas lain ------------- */
  /* Tombol [data-salin-buka] di judul kartu formulir berkas. Berkas sumbernya
     dipilih dari /berkas/salin/daftar; halamannya (/berkas/<id>) dibaca dan
     kartu ber-data-salin-kartu yang sama diambil isiannya — nama medannya
     pasti sama karena dirakit fungsi yang sama. Baris dinamis (pihak lain,
     riwayat, dokumen, pendapat) diganti seluruhnya. Isian di
     data-salin-kecuali tidak disentuh. Belum tersimpan sebelum Simpan. */
  function pasangSalin() {
    var form = document.getElementById("form-berkas");
    if (!form || !form.querySelector("[data-salin-buka]")) return;
    var kecuali = (form.dataset.salinKecuali || "").split(/\s+/);
    var kini = (form.getAttribute("action").match(/\/berkas\/(\d+)$/) || [])[1];
    var daftar = null;

    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }
    function picu(el, jenis) { el.dispatchEvent(new Event(jenis, { bubbles: true })); }
    function dalamDinamis(el) { return el.closest("[data-dinamis]") || el.closest("template"); }

    function muatDaftar() {
      if (!daftar) {
        daftar = fetch("/berkas/salin/daftar", { credentials: "same-origin" })
          .then(function (r) {
            if (!r.ok) throw new Error("Daftar berkas tidak bisa dimuat.");
            return r.json();
          })
          .then(function (xs) { return xs.filter(function (x) { return String(x.id) !== kini; }); });
        daftar.catch(function () { daftar = null; });
      }
      return daftar;
    }

    function ambilKartu(id, kunci) {
      return fetch("/berkas/salin/" + id, { credentials: "same-origin" }).then(function (r) {
        if (!r.ok || r.redirected) throw new Error("Berkas " + id + " tidak ditemukan.");
        return r.text();
      }).then(function (html) {
        var dok = new DOMParser().parseFromString(html, "text/html");
        var kartu = dok.querySelector('[data-salin-kartu="' + kunci + '"]');
        /* Dokumen yang disisipkan di antara slot baku tetap dokumen tambahan:
           ikut ditawarkan di sini. */
        var w = kunci === "dokumen" && kartu && kartu.querySelector('[data-dinamis="dokumen"]');
        if (w) [].slice.call(dok.querySelectorAll('[data-salin-kartu="baku"] .badan > .baris'))
          .reverse().forEach(function (b) { w.prepend(b); });
        return kartu;
      });
    }

    function salinIsian(kartu, sumber) {
      var n = 0;
      sumber.querySelectorAll("[data-dinamis]").forEach(function (wS) {
        var wK = kartu.querySelector('[data-dinamis="' + wS.dataset.dinamis + '"]');
        if (!wK) return;
        var contoh = wK.querySelector("template");
        [].slice.call(wK.children).forEach(function (b) {
          if (b.classList.contains("baris")) b.remove();
        });
        [].slice.call(wS.children).forEach(function (b) {
          if (!b.classList.contains("baris")) return;
          wK.insertBefore(document.importNode(b, true), contoh);
          n++;
        });
        urutanBerubah(wK);
      });

      var asal = {};
      sumber.querySelectorAll("input[name],select[name],textarea[name]").forEach(function (el) {
        if (dalamDinamis(el) || el.type === "file" || kecuali.indexOf(el.name) >= 0) return;
        (asal[el.name] = asal[el.name] || []).push(el);
      });
      Object.keys(asal).forEach(function (nama) {
        var tujuan = [].filter.call(kartu.querySelectorAll("[name]"), function (el) {
          return el.name === nama && !dalamDinamis(el);
        });
        asal[nama].forEach(function (s, i) {
          var t = tujuan[i];
          if (!t || t.disabled) return;
          if (t.type === "checkbox" || t.type === "radio") {
            if (t.checked === s.checked) return;
            t.checked = s.checked;
          } else {
            var v = s.value;
            if (t.tagName === "SELECT" && !Array.prototype.some.call(t.options, function (o) {
              return o.value === v; })) return;
            if (t.value === v) return;
            t.value = v;
          }
          if (t.type !== "hidden") t.classList.add("tersinkron");
          picu(t, "input");
          picu(t, "change");
          n++;
        });
      });
      return n;
    }

    /* Kartu ber-data-salin-pilih: isian sumber tidak langsung menimpa, tetapi
       tampil di panel untuk dicari, dicentang, dan disunting.
       - "baris" (Dokumen tambahan & alas hak): baris yang dicentang
         ditambahkan ke kartu ini; baris yang sudah ada dibiarkan.
       - "slot" (Dokumen baku): hanya slot sumber yang terisi yang tampil; slot
         yang dicentang menimpa slot yang sama, slot lain tidak berubah.
       Isian di panel tidak bernama (namanya di data-nama), jadi tidak ikut
       terkirim Simpan; for/id dibuang supaya labelnya tidak menunjuk isian asli. */
    function terisi(el) {
      return [].some.call(el.querySelectorAll("textarea,input:not([type=hidden])"),
        function (x) { return x.value.trim() !== ""; });
    }
    function teksBaris(el) {
      return [].map.call(el.querySelectorAll("textarea,input,select"), function (x) {
        return x.tagName === "SELECT" ? (x.selectedOptions[0] || {}).textContent || "" : x.value;
      }).join(" ").toLowerCase();
    }

    function tampilPilihan(kartu, sumber, panel, nama) {
      var lama = panel.querySelector(".salin-pilih");
      if (lama) lama.remove();
      var slot = kartu.dataset.salinPilih === "slot";
      var wK = slot ? null : kartu.querySelector("[data-dinamis]");
      var wS = wK && sumber.querySelector('[data-dinamis="' + wK.dataset.dinamis + '"]');
      // Satuan yang bisa dicentang: isi tiap baris, atau tiap slot yang terisi.
      var baris = slot
        ? [].filter.call(sumber.querySelectorAll(".baku"), terisi)
        : (wS ? [].filter.call(wS.children, function (b) {
            return b.classList.contains("baris"); }).map(function (b) {
              return b.querySelector(".isi"); }).filter(Boolean) : []);
      var jenis = slot ? "dokumen baku terisi" : "dokumen";
      var kotak = document.createElement("div");
      kotak.className = "salin-pilih";
      var idCari = "salin-cari-" + kartu.dataset.salinKartu;
      kotak.innerHTML =
        '<div class="salin-pilih-kepala"><b>' + baris.length + " " + jenis + "</b> di " + nama +
        '</div><div class="salin-baris"><input id="' + idCari + '" type="search"' +
        ' autocomplete="off" aria-label="Cari dokumen"' +
        ' placeholder="Cari dokumen, mis. surat kuasa…" data-salin-cari>' +
        '<label class="salin-semua"><input type="checkbox" data-salin-semua> ' +
        "Centang semua yang tampil</label></div>" +
        '<div class="salin-pilih-daftar" data-salin-daftar></div>' +
        '<p class="petunjuk salin-kosong" data-salin-kosong hidden></p>' +
        '<div class="salin-baris"><button type="button" class="btn utama kecil"' +
        " data-salin-tambah disabled>Salin yang dicentang (0)</button></div>";
      panel.appendChild(kotak);
      var daftarEl = kotak.querySelector("[data-salin-daftar]");
      var cari = kotak.querySelector("[data-salin-cari]");
      var semua = kotak.querySelector("[data-salin-semua]");
      var kosong = kotak.querySelector("[data-salin-kosong]");
      var tambah = kotak.querySelector("[data-salin-tambah]");

      baris.forEach(function (isi, i) {
        var butir = document.createElement("div");
        butir.className = "salin-butir";
        butir.innerHTML = '<label class="salin-centang"><input type="checkbox"' +
          ' data-salin-centang aria-label="Salin dokumen ' + (i + 1) + '"> ' + (i + 1) +
          '.</label><div class="isi"></div>';
        var badan = butir.querySelector(".isi");
        badan.appendChild(document.importNode(isi, true));
        // Tombol, pratinjau, dan petunjuk slot hanya berguna di kartu aslinya.
        badan.querySelectorAll("button,.pratinjau-sk,.petunjuk").forEach(function (x) {
          x.remove(); });
        badan.querySelectorAll("[id],label[for]").forEach(function (el) {
          el.removeAttribute("id");
          el.removeAttribute("for");
        });
        badan.querySelectorAll("[name]").forEach(function (el) {
          el.dataset.nama = el.name;
          el.removeAttribute("name");
        });
        daftarEl.appendChild(butir);
      });

      function tampil() {
        return [].filter.call(daftarEl.children, function (b) { return !b.hidden; });
      }
      function hitung() {
        var n = daftarEl.querySelectorAll("[data-salin-centang]:checked").length;
        tambah.textContent = "Salin yang dicentang (" + n + ")";
        tambah.disabled = !n;
        var t = tampil();
        var c = t.filter(function (b) {
          return b.querySelector("[data-salin-centang]").checked; }).length;
        semua.checked = t.length > 0 && c === t.length;
        semua.indeterminate = c > 0 && c < t.length;
        semua.disabled = !t.length;
      }
      function saring() {
        var kata = cari.value.toLowerCase().split(/\s+/).filter(Boolean);
        daftarEl.querySelectorAll(".salin-butir").forEach(function (b) {
          var isi = b.querySelector(".isi");
          var judul = [].map.call(isi.querySelectorAll("label"), function (l) {
            return l.textContent; }).join(" ").toLowerCase();
          var teks = judul + " " + teksBaris(isi);
          b.hidden = !kata.every(function (k) { return teks.indexOf(k) >= 0; });
        });
        var ada = tampil().length;
        kosong.hidden = ada > 0;
        kosong.textContent = !baris.length ? (slot
            ? "Dokumen baku berkas itu belum ada yang terisi."
            : "Berkas itu tidak punya dokumen tambahan.")
          : "Tidak ada dokumen yang cocok dengan \u201c" + cari.value.trim() + "\u201d.";
        hitung();
      }

      daftarEl.addEventListener("change", function (ev) {
        if (ev.target.matches("[data-salin-centang]")) {
          ev.target.closest(".salin-butir").classList.toggle("terpilih", ev.target.checked);
        }
        hitung();
      });
      // Menyunting isian sebuah dokumen berarti ingin menyalinnya.
      daftarEl.addEventListener("input", function (ev) {
        var b = ev.target.closest(".salin-butir");
        var c = b && b.querySelector("[data-salin-centang]");
        if (c && ev.target !== c && !c.checked) {
          c.checked = true;
          b.classList.add("terpilih");
          hitung();
        }
      });
      semua.addEventListener("change", function () {
        tampil().forEach(function (b) {
          b.querySelector("[data-salin-centang]").checked = semua.checked;
          b.classList.toggle("terpilih", semua.checked);
        });
        hitung();
      });
      cari.addEventListener("input", saring);
      cari.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") ev.preventDefault();
      });

      tambah.addEventListener("click", function () {
        var n = 0;
        daftarEl.querySelectorAll(".salin-butir").forEach(function (b) {
          if (!b.querySelector("[data-salin-centang]").checked) return;
          if (slot) {
            b.querySelectorAll("[data-nama]").forEach(function (s) {
              var t = [].filter.call(kartu.querySelectorAll("[name]"), function (x) {
                return x.name === s.dataset.nama && !x.closest(".salin-panel"); })[0];
              if (!t || t.disabled) return;
              if (t.tagName === "SELECT" && ![].some.call(t.options, function (o) {
                return o.value === s.value; })) return;
              t.value = s.value;
              t.classList.add("tersinkron");
              picu(t, "input");
              picu(t, "change");
            });
            n++;
            return;
          }
          var contoh = wK.querySelector("template");
          var frag = document.importNode(contoh.content, true);
          var baru = frag.querySelector(".baris");
          var asalEl = b.querySelectorAll("[data-nama]");
          var tujuan = baru.querySelectorAll("[name]");
          asalEl.forEach(function (s) {
            var t = [].filter.call(tujuan, function (x) {
              return x.name === s.dataset.nama; })[0];
            /* Tempat sisipannya di berkas asal tidak ikut: jatuhnya di kartu ini. */
            if (t && t.name !== "dokumen_setelah") t.value = s.value;
          });
          baru.classList.add("tersinkron");
          wK.appendChild(frag);
          n++;
        });
        if (wK) urutanBerubah(wK);
        kotak.remove();
        hasil.innerHTML = '<div class="pesan baik" style="margin:.5rem 0 0"><div><b>' + n +
          (slot ? " dokumen baku</b> disalin dari " : " dokumen</b> ditambahkan dari ") +
          nama + ". Periksa, lalu tekan <b>Simpan</b>.</div></div>";
      });
      var hasil = panel.querySelector("[data-salin-hasil]");

      saring();
      (baris.length ? cari : panel.querySelector("input")).focus();
    }

    function tutupPanel(panel, tombol) {
      panel.remove();
      tombol.setAttribute("aria-expanded", "false");
      tombol.focus();
    }

    function bukaPanel(kartu, tombol) {
      var panel = kartu.querySelector(".salin-panel");
      if (panel) { tutupPanel(panel, tombol); return; }
      var idList = "salin-daftar-" + kartu.dataset.salinKartu;
      panel = document.createElement("div");
      panel.className = "salin-panel";
      panel.innerHTML =
        '<label for="' + idList + '-isi">Salin isian kartu ini dari berkas</label>' +
        '<div class="salin-baris"><input id="' + idList + '-isi" list="' + idList + '"' +
        ' autocomplete="off" placeholder="ketik nama pemohon, nomor berkas, atau nama petugas…">' +
        '<datalist id="' + idList + '"></datalist>' +
        '<button type="button" class="btn utama kecil" data-salin-jalankan>Salin</button>' +
        '<button type="button" class="btn kecil" data-salin-tutup>Batal</button></div>' +
        '<div class="petunjuk">' + (kartu.dataset.salinPilih === "slot"
          ? "Dokumen baku berkas itu yang terisi ditampilkan dulu: cari, centang, dan " +
            "sunting yang perlu. Hanya slot yang dicentang yang ditimpa; slot lain tetap."
          : kartu.hasAttribute("data-salin-pilih")
          ? "Dokumen berkas itu ditampilkan dulu: cari, centang, dan sunting yang perlu. " +
            "Hanya yang dicentang ditambahkan; dokumen yang sudah ada tidak dihapus."
          : "Isian kartu ini akan ditimpa. Nomor berkas, status, nomor Risalah, dan " +
            "nomor SK tidak ikut.") + " Belum tersimpan sebelum <b>Simpan</b>.</div>" +
        '<div data-salin-hasil aria-live="polite"></div>';
      kartu.querySelector("h2").insertAdjacentElement("afterend", panel);
      tombol.setAttribute("aria-expanded", "true");
      var isi = panel.querySelector("input");
      var dl = panel.querySelector("datalist");
      var hasil = panel.querySelector("[data-salin-hasil]");
      var pesan = function (kelas, html) {
        hasil.innerHTML = '<div class="pesan ' + kelas + '" style="margin:.5rem 0 0"><div>' +
          html + "</div></div>";
      };
      var butir = [];
      muatDaftar().then(function (xs) {
        butir = xs;
        dl.innerHTML = xs.map(function (x) {
          return '<option value="' + esc(x.label) + '">';
        }).join("");
        if (!xs.length) pesan("ingat", "Belum ada berkas lain yang bisa disalin.");
      }).catch(function (ex) { pesan("galat", esc(ex.message)); });
      isi.focus();

      function jalankan() {
        var teks = isi.value.trim();
        var x = butir.filter(function (b) { return b.label === teks; })[0];
        var id = x ? x.id : (/^\d+$/.test(teks) ? Number(teks) : null);
        if (!id) { pesan("galat", "Pilih berkas dari daftar."); return; }
        if (String(id) === kini) { pesan("galat", "Itu berkas ini sendiri."); return; }
        var nama = esc(x ? x.label : "berkas " + id);
        pesan("ingat", "Membaca " + nama + "…");
        ambilKartu(id, kartu.dataset.salinKartu).then(function (sumber) {
          if (!sumber) {
            pesan("galat", "Kartu ini tidak ada di berkas itu — jenis haknya mungkin berbeda.");
            return;
          }
          if (kartu.hasAttribute("data-salin-pilih")) {
            hasil.innerHTML = "";
            tampilPilihan(kartu, sumber, panel, nama);
            return;
          }
          var n = salinIsian(kartu, sumber);
          pesan(n ? "baik" : "ingat", n
            ? "<b>" + n + " isian</b> disalin dari " + nama + ". Periksa, lalu tekan <b>Simpan</b>."
            : "Tidak ada yang berubah — isiannya sudah sama.");
        }).catch(function (ex) { pesan("galat", esc(ex.message)); });
      }
      panel.querySelector("[data-salin-jalankan]").addEventListener("click", jalankan);
      panel.querySelector("[data-salin-tutup]").addEventListener("click", function () {
        tutupPanel(panel, tombol);
      });
      isi.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { ev.preventDefault(); jalankan(); }
        if (ev.key === "Escape") { ev.preventDefault(); tutupPanel(panel, tombol); }
      });
    }

    form.querySelectorAll("[data-salin-buka]").forEach(function (tombol) {
      tombol.setAttribute("aria-expanded", "false");
      tombol.addEventListener("click", function (ev) {
        ev.preventDefault();
        bukaPanel(tombol.closest("[data-salin-kartu]"), tombol);
      });
    });
  }

  /* ------------- cari & ganti teks per tab (Ctrl+H) ------------- */
  /* Jendela melayang seperti Find & Replace di Word. Dibuka tombol
     [data-ganti-buka] di atas tiap panel atau Ctrl+H, dan selalu bekerja pada
     tab yang sedang aktif (ikut pindah bila tabnya diganti). Hanya isian teks
     (input teks dan textarea) milik form-berkas yang tampil di tab itu;
     pilihan, tanggal, angka, medan tersembunyi, isian yang dimatikan, contoh
     baris (<template>), kartu yang disembunyikan, dan nomor di
     data-salin-kecuali tidak disentuh. Belum tersimpan sebelum Simpan.
     Jendelanya dipasang di <body>, di luar form-berkas: Enter di sini tidak
     mengirim formulir, dan ketikan di sini tidak dianggap mengubah berkas. */
  var JENIS_TEKS = ["text", "search", "email", "tel", "url", ""];

  function pasangGanti() {
    var form = document.getElementById("form-berkas");
    if (!form || !document.querySelector("[data-ganti-buka]")) return;
    var kecuali = (form.dataset.salinKecuali || "").split(/\s+/);
    var jendela = null, kini = null, sorot = null, asal = null;
    var el = {};

    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }
    function picu(t, jenis) { t.dispatchEvent(new Event(jenis, { bubbles: true })); }

    /* Panel tab yang sedang tampil, asal punya tombol Cari & ganti. */
    function panelAktif() {
      var p = document.querySelector(".panel.aktif");
      return p && p.querySelector("[data-ganti-buka]") ? p : null;
    }
    function namaTab(p) {
      var t = p && document.querySelector('button[data-panel="' + p.id + '"]');
      return t ? t.firstChild.textContent.trim() : "";
    }
    function medan(panel) {
      if (!panel) return [];
      return [].filter.call(panel.querySelectorAll("input[name],textarea[name]"), function (x) {
        if (x.form !== form || x.closest("template")) return false;
        if (x.readOnly || x.matches(":disabled") || kecuali.indexOf(x.name) >= 0) return false;
        if (!x.getClientRects().length) return false;               /* kartu tersembunyi */
        return x.tagName === "TEXTAREA" ||
          JENIS_TEKS.indexOf((x.getAttribute("type") || "").toLowerCase()) >= 0;
      });
    }
    function pola() {
      return new RegExp(el.cari.value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
                        el.peka.checked ? "g" : "gi");
    }
    /* Semua temuan di tab aktif, urut seperti di layar: [{m, a, b}] */
    function temuan() {
      var hasil = [];
      if (!el.cari.value) return hasil;
      var re = pola();
      medan(panelAktif()).forEach(function (m) {
        re.lastIndex = 0;
        var x;
        while ((x = re.exec(m.value))) hasil.push({ m: m, a: x.index, b: x.index + x[0].length });
      });
      return hasil;
    }
    function label(m) {
      /* bidang()/_isian() di web.py: <div><label>…</label><input></div> */
      var l = (m.labels && m.labels[0]) || m.closest("label");
      for (var w = m.parentElement; !l && w && w !== form; w = w.parentElement) {
        l = w.querySelector(":scope > label");
      }
      var t = l ? (l.firstChild && l.firstChild.nodeType === 3 ? l.firstChild.textContent
                                                               : l.textContent) : "";
      return (t || m.name).replace(/\s+/g, " ").replace(/\s*\*\s*$/, "").trim();
    }

    function pesan(kelas, html) {
      el.hasil.className = "ganti-hasil" + (kelas ? " " + kelas : "");
      el.hasil.innerHTML = html || "";
    }
    function lepasSorot() {
      if (sorot) sorot.classList.remove("ganti-sorot");
      sorot = null;
    }
    function lupakan() { kini = null; lepasSorot(); el.cuplik.innerHTML = ""; }

    function tampilkan(t, i, n, putar) {
      kini = t;
      lepasSorot();
      sorot = t.m;
      sorot.classList.add("ganti-sorot");
      sorot.scrollIntoView({ block: "center", behavior: "smooth" });
      try { sorot.setSelectionRange(t.a, t.b); } catch (e) {}
      var v = t.m.value, awal = Math.max(0, t.a - 40), akhir = Math.min(v.length, t.b + 40);
      el.cuplik.innerHTML = "<b>" + esc(label(t.m)) + "</b><span>" +
        (awal > 0 ? "…" : "") + esc(v.slice(awal, t.a)) + "<mark>" + esc(v.slice(t.a, t.b)) +
        "</mark>" + esc(v.slice(t.b, akhir)) + (akhir < v.length ? "…" : "") + "</span>";
      pesan("", "<b>" + (i + 1) + "</b> dari " + n +
        (putar ? " · kembali ke awal tab" : ""));
    }

    /* Hitungan saja, tanpa melompat — saat teks dicari atau tabnya berubah. */
    function segarkan() {
      lupakan();
      var p = panelAktif();
      el.judul.textContent = "Cari & ganti" + (p ? " · tab " + namaTab(p) : "");
      [el.berikut, el.satu, el.semua].forEach(function (b) { b.disabled = !p; });
      if (!p) { pesan("galat", "Tab ini tidak berisi isian teks."); return; }
      if (!el.cari.value) { pesan("", ""); return; }
      var t = temuan();
      var isian = t.filter(function (x, i) { return !i || t[i - 1].m !== x.m; }).length;
      pesan(t.length ? "" : "galat", t.length
        ? "Ditemukan <b>" + t.length + " kali</b> di " + isian + " isian."
        : "Teks itu tidak ditemukan di tab ini.");
    }

    /* Temuan pertama sesudah posisi (isian, huruf ke-); habis -> ke awal. */
    function lompat(posM, posA) {
      if (!panelAktif()) { segarkan(); return; }
      if (!el.cari.value) { pesan("galat", "Isi dulu teks yang dicari."); el.cari.focus(); return; }
      var t = temuan();
      if (!t.length) { lupakan(); pesan("galat", "Teks itu tidak ditemukan di tab ini."); return; }
      var urut = medan(panelAktif()), i = 0, putar = false;
      var k = posM ? urut.indexOf(posM) : -1;
      if (k >= 0) {
        i = -1;
        for (var j = 0; j < t.length; j++) {
          var u = urut.indexOf(t[j].m);
          if (u > k || (u === k && t[j].a >= posA)) { i = j; break; }
        }
        if (i < 0) { i = 0; putar = true; }
      }
      tampilkan(t[i], i, t.length, putar);
    }
    function berikutnya() { lompat(kini && kini.m, kini ? kini.b : 0); }

    /* Ganti temuan yang sedang disorot (bila masih utuh), lalu ke berikutnya. */
    function gantiSatu() {
      if (!kini || !el.cari.value) { berikutnya(); return; }
      var m = kini.m, v = m.value, re = pola();
      re.lastIndex = kini.a;
      var x = re.exec(v);
      if (!x || x.index !== kini.a || medan(panelAktif()).indexOf(m) < 0) { berikutnya(); return; }
      var baru = el.ganti.value;
      m.value = v.slice(0, x.index) + baru + v.slice(x.index + x[0].length);
      m.classList.add("tersinkron");
      picu(m, "input");
      picu(m, "change");
      /* Lanjut sesudah teks pengganti, supaya "budi" -> "budi santoso" tak berputar. */
      lompat(m, x.index + baru.length);
    }

    function gantiSemua() {
      if (!el.cari.value) { pesan("galat", "Isi dulu teks yang dicari."); el.cari.focus(); return; }
      var re = pola(), baru = el.ganti.value, kali = 0, isian = 0;
      lupakan();
      medan(panelAktif()).forEach(function (m) {
        var x = m.value.match(re);
        if (!x) return;
        kali += x.length;
        /* Fungsi pengganti: "$&" dan kawan-kawan di teks pengganti tetap harfiah. */
        var v = m.value.replace(re, function () { return baru; });
        if (v === m.value) return;
        m.value = v;
        isian++;
        m.classList.add("tersinkron");
        picu(m, "input");
        picu(m, "change");
      });
      pesan(isian ? "baik" : "galat", isian
        ? "<b>" + kali + " kali</b> diganti di " + isian + " isian. Periksa, lalu tekan <b>Simpan</b>."
        : kali ? "Tidak ada yang berubah — teks penggantinya sama."
               : "Teks itu tidak ditemukan di tab ini.");
    }

    function rakit() {
      jendela = document.createElement("div");
      jendela.className = "ganti-jendela";
      jendela.hidden = true;
      jendela.setAttribute("role", "dialog");
      jendela.setAttribute("aria-labelledby", "ganti-judul");
      jendela.innerHTML =
        '<div class="ganti-kepala"><b id="ganti-judul">Cari &amp; ganti</b>' +
        '<button type="button" class="ganti-x" data-ganti-tutup aria-label="Tutup">&times;</button></div>' +
        '<div class="ganti-badan">' +
        '<label for="ganti-cari">Cari</label><input id="ganti-cari" autocomplete="off">' +
        '<label for="ganti-ganti">Ganti dengan</label><input id="ganti-ganti" autocomplete="off">' +
        '<label class="centang-sebaris ganti-peka"><input type="checkbox" id="ganti-peka">' +
        ' Cocokkan huruf besar/kecil</label>' +
        '<div class="ganti-cuplik" aria-live="polite"></div>' +
        '<div class="ganti-hasil" aria-live="polite"></div>' +
        '<div class="ganti-aksi">' +
        '<button type="button" class="btn utama kecil" data-ganti-berikut>Cari berikutnya</button>' +
        '<button type="button" class="btn kecil" data-ganti-satu>Ganti</button>' +
        '<button type="button" class="btn kecil" data-ganti-semua>Ganti semua</button>' +
        '<button type="button" class="btn kecil sunyi" data-ganti-tutup>Tutup</button></div>' +
        '<div class="petunjuk">Hanya isian teks di tab ini. Nomor berkas, status, nomor Risalah, ' +
        'dan nomor SK tidak ikut. Belum tersimpan sebelum <b>Simpan</b>.</div></div>';
      document.body.appendChild(jendela);
      var q = function (s) { return jendela.querySelector(s); };
      el = { judul: q("#ganti-judul"), cari: q("#ganti-cari"), ganti: q("#ganti-ganti"),
             peka: q("#ganti-peka"), cuplik: q(".ganti-cuplik"), hasil: q(".ganti-hasil"),
             berikut: q("[data-ganti-berikut]"), satu: q("[data-ganti-satu]"),
             semua: q("[data-ganti-semua]") };
      el.cari.addEventListener("input", segarkan);
      el.peka.addEventListener("change", segarkan);
      el.berikut.addEventListener("click", berikutnya);
      el.satu.addEventListener("click", gantiSatu);
      el.semua.addEventListener("click", gantiSemua);
      jendela.querySelectorAll("[data-ganti-tutup]").forEach(function (b) {
        b.addEventListener("click", tutup);
      });
      jendela.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") { ev.preventDefault(); tutup(); return; }
        /* Enter di kolom teks = Cari berikutnya, seperti di Word. */
        if (ev.key === "Enter" && ev.target.tagName === "INPUT" && ev.target.type !== "checkbox") {
          ev.preventDefault();
          berikutnya();
        }
      });
      /* Pindah tab saat jendela terbuka: pencarian ikut ke tab yang baru. */
      document.querySelectorAll('.tab[role="tablist"]').forEach(function (t) {
        ["click", "keydown"].forEach(function (j) {
          t.addEventListener(j, function () {
            setTimeout(function () { if (!jendela.hidden) segarkan(); }, 0);
          });
        });
      });
    }

    function buka() {
      if (!jendela) rakit();
      var aktif = document.activeElement;
      /* Teks yang sedang diblok di sebuah isian langsung jadi teks dicari. */
      var pilih = "";
      if (aktif && aktif.form === form && typeof aktif.selectionStart === "number" &&
          aktif.selectionEnd > aktif.selectionStart) {
        pilih = aktif.value.slice(aktif.selectionStart, aktif.selectionEnd);
      }
      if (!jendela.contains(aktif)) asal = aktif;
      if (pilih && pilih.indexOf("\n") < 0) el.cari.value = pilih;
      jendela.hidden = false;
      document.querySelectorAll("[data-ganti-buka]").forEach(function (b) {
        b.setAttribute("aria-expanded", "true");
      });
      segarkan();
      el.cari.focus();
      el.cari.select();
    }

    function tutup() {
      if (!jendela || jendela.hidden) return;
      jendela.hidden = true;
      document.querySelectorAll("[data-ganti-buka]").forEach(function (b) {
        b.setAttribute("aria-expanded", "false");
      });
      /* Kursor kembali ke temuan terakhir (terpilih), atau ke asal semula. */
      var ke = kini && document.contains(kini.m) ? kini.m : asal;
      var t = kini;
      lepasSorot();
      kini = null;
      if (ke && ke.focus) {
        ke.focus({ preventScroll: !!t });
        if (t) { try { ke.setSelectionRange(t.a, t.b); } catch (e) {} }
      }
    }

    document.querySelectorAll("[data-ganti-buka]").forEach(function (tombol) {
      tombol.setAttribute("aria-expanded", "false");
      tombol.addEventListener("click", function (ev) {
        ev.preventDefault();
        buka();
      });
    });

    /* Ctrl+H. Di halaman ini saja menggantikan Riwayat peramban. (Cmd+H di Mac
       menyembunyikan peramban dan tidak bisa dicegah halaman, jadi tidak dipakai.) */
    document.addEventListener("keydown", function (ev) {
      if (!ev.ctrlKey || ev.metaKey || ev.altKey || ev.shiftKey) return;
      if ((ev.key || "").toLowerCase() !== "h") return;
      ev.preventDefault();
      buka();
    });
  }

  /* ------------- ubah huruf, seperti tombol Aa di Word (Ctrl+Shift+U) ------------- */
  /* Berlaku di semua halaman, untuk isian teks yang sedang (atau terakhir)
     disentuh: teks yang diblok saja, atau seluruh isinya bila tak ada yang
     diblok. Menu kecil muncul di bawah isian; pilih dengan klik, panah+Enter,
     atau angka 1-5. Ditulis lewat execCommand supaya Ctrl+Z tetap bisa. */
  var JENIS_HURUF = [
    { k: "kalimat", label: "Kalimat biasa." },
    { k: "kecil", label: "huruf kecil" },
    { k: "besar", label: "HURUF BESAR" },
    { k: "kata", label: "Kapital Tiap Kata" },
    { k: "balik", label: "bALIK hURUF" }
  ];

  function ubahHuruf(teks, jenis) {
    var s = String(teks == null ? "" : teks);
    var kecil = function (x) { return x.toLocaleLowerCase("id"); };
    var besar = function (x) { return x.toLocaleUpperCase("id"); };
    switch (jenis) {
      case "kecil": return kecil(s);
      case "besar": return besar(s);
      case "kata":
        /* Huruf pertama sesudah awal teks atau tanda baca (kecuali apostrof):
           "jl. a. yani" -> "Jl. A. Yani", "ma'rufah" -> "Ma'rufah", "2a" tetap. */
        return kecil(s).replace(/(^|[^\p{L}\p{N}'’])(\p{L})/gu, function (m, a, h) {
          return a + besar(h);
        });
      case "kalimat":
        return kecil(s).replace(/(^[^\p{L}\p{N}]*|[.!?]\s+|\n[^\p{L}\p{N}]*)(\p{L})/gu,
          function (m, a, h) { return a + besar(h); });
      case "balik":
        return s.replace(/\p{L}/gu, function (h) {
          var b = besar(h);
          return h === b ? kecil(h) : b;
        });
    }
    return s;
  }
  window.SipantasHuruf = { ubah: ubahHuruf };

  function pasangUbahHuruf() {
    var menu = null, sasaran = null, pemicu = null, pilihan = 0, terakhir = null;

    function bisaDiubah(x) {
      if (!x || !x.tagName || x.readOnly || x.matches(":disabled")) return false;
      if (x.closest("template, .huruf-menu")) return false;
      return x.tagName === "TEXTAREA" || (x.tagName === "INPUT" &&
        JENIS_TEKS.indexOf((x.getAttribute("type") || "").toLowerCase()) >= 0);
    }
    /* Ingat isian teks terakhir, supaya tombol "Ubah huruf" (yang merebut
       fokus) tetap tahu isian mana dan blok mana yang dimaksud. */
    document.addEventListener("focusin", function (ev) {
      if (bisaDiubah(ev.target)) terakhir = ev.target;
    });

    /* Rentang yang diubah: blok bila ada, selain itu seluruh isian. */
    function rentang(x) {
      var a = x.selectionStart, b = x.selectionEnd;
      return typeof a === "number" && b > a ? { a: a, b: b, blok: true }
                                            : { a: 0, b: x.value.length, blok: false };
    }
    function potong(s, n) { s = s.replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n) + "…" : s; }

    function rakit() {
      menu = document.createElement("div");
      menu.className = "huruf-menu";
      menu.hidden = true;
      menu.innerHTML = '<div class="huruf-kepala"></div><div role="menu" aria-label="Ubah huruf">' +
        JENIS_HURUF.map(function (j, i) {
          return '<button type="button" role="menuitem" tabindex="-1" data-huruf="' + j.k + '">' +
            '<span>' + j.label + '</span><kbd aria-hidden="true">' + (i + 1) + "</kbd></button>";
        }).join("") + '</div><div class="huruf-pratinjau" aria-live="polite"></div>';
      document.body.appendChild(menu);
      var butir = menu.querySelectorAll("[data-huruf]");
      butir.forEach(function (b, i) {
        b.addEventListener("click", function () { terapkan(JENIS_HURUF[i].k); });
        b.addEventListener("mousemove", function () { if (pilihan !== i) sorot(i); });
      });
      /* Pilihan menu menjaga fokus isian tetap di menu, bukan di halaman. */
      menu.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      menu.addEventListener("keydown", function (ev) {
        var n = JENIS_HURUF.length;
        if (ev.key === "Escape") { ev.preventDefault(); tutup(true); }
        else if (ev.key === "ArrowDown") { ev.preventDefault(); sorot((pilihan + 1) % n); }
        else if (ev.key === "ArrowUp") { ev.preventDefault(); sorot((pilihan + n - 1) % n); }
        else if (ev.key === "Home") { ev.preventDefault(); sorot(0); }
        else if (ev.key === "End") { ev.preventDefault(); sorot(n - 1); }
        else if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); terapkan(JENIS_HURUF[pilihan].k); }
        else if (/^[1-5]$/.test(ev.key)) { ev.preventDefault(); terapkan(JENIS_HURUF[+ev.key - 1].k); }
        else if (ev.key === "Tab") { ev.preventDefault(); tutup(true); }
      });
      document.addEventListener("mousedown", function (ev) {
        if (!menu.hidden && !menu.contains(ev.target) && (!pemicu || !pemicu.contains(ev.target))) tutup(false);
      });
      window.addEventListener("resize", function () { tutup(false); });
      window.addEventListener("scroll", function () { if (!menu.hidden) letakkan(); }, true);
    }

    function sorot(i) {
      pilihan = i;
      var butir = menu.querySelectorAll("[data-huruf]");
      butir.forEach(function (b, j) { b.classList.toggle("aktif", j === i); });
      butir[i].focus();
      var pr = menu.querySelector(".huruf-pratinjau");
      if (!sasaran) { pr.textContent = ""; return; }
      var r = rentang(sasaran), asli = sasaran.value.slice(r.a, r.b);
      pr.textContent = asli.trim() ? potong(ubahHuruf(asli, JENIS_HURUF[i].k), 60) : "";
    }

    function letakkan() {
      var acuan = (sasaran && sasaran.getClientRects().length ? sasaran : pemicu);
      if (!acuan) return;
      var k = acuan.getBoundingClientRect(), lebar = menu.offsetWidth, tinggi = menu.offsetHeight;
      var kiri = Math.min(Math.max(8, k.left), window.innerWidth - lebar - 8);
      var atas = k.bottom + 6;
      if (atas + tinggi > window.innerHeight - 8) atas = Math.max(8, k.top - tinggi - 6);
      menu.style.left = kiri + "px";
      menu.style.top = atas + "px";
    }

    function buka(x, dari) {
      if (!menu) rakit();
      sasaran = x && document.contains(x) && bisaDiubah(x) ? x : null;
      pemicu = dari || null;
      var kepala = menu.querySelector(".huruf-kepala");
      menu.querySelectorAll("[data-huruf]").forEach(function (b) { b.disabled = !sasaran; });
      if (!sasaran) {
        kepala.innerHTML = "<b>Ubah huruf</b><span>Klik dulu isian yang hurufnya ingin diubah.</span>";
      } else {
        var r = rentang(sasaran);
        kepala.innerHTML = "<b>Ubah huruf</b><span>" + (r.blok ? "teks yang diblok" : "seluruh isian") +
          (r.a === r.b ? " (kosong)" : "") + "</span>";
      }
      menu.hidden = false;
      if (pemicu) pemicu.setAttribute("aria-expanded", "true");
      letakkan();
      if (sasaran) {
        sorot(pilihan);
      } else {
        menu.querySelector(".huruf-pratinjau").textContent = "";
        menu.tabIndex = -1;
        menu.focus();
      }
    }

    function tutup(kembali) {
      if (!menu || menu.hidden) return;
      menu.hidden = true;
      if (pemicu) pemicu.setAttribute("aria-expanded", "false");
      if (kembali) {
        var ke = sasaran || pemicu;
        if (ke && document.contains(ke)) ke.focus({ preventScroll: true });
      }
      sasaran = null;
      pemicu = null;
    }

    function terapkan(jenis) {
      var x = sasaran;
      if (!x) return;
      var r = rentang(x), asli = x.value.slice(r.a, r.b), baru = ubahHuruf(asli, jenis);
      tutup(false);
      x.focus({ preventScroll: true });
      if (baru !== asli) {
        x.setSelectionRange(r.a, r.b);
        var ok = false;
        try { ok = document.execCommand("insertText", false, baru); } catch (e) {}
        if (!ok || x.value.slice(r.a, r.a + baru.length) !== baru) {
          x.setRangeText(baru, r.a, r.b);
          x.dispatchEvent(new Event("input", { bubbles: true }));
        }
        x.dispatchEvent(new Event("change", { bubbles: true }));
        x.classList.add("tersinkron");
      }
      /* Bloknya tetap, supaya bisa langsung diubah lagi seperti di Word. */
      if (r.blok) x.setSelectionRange(r.a, r.a + baru.length);
      else x.setSelectionRange(baru.length, baru.length);
    }

    document.querySelectorAll("[data-huruf-buka]").forEach(function (tombol) {
      tombol.addEventListener("click", function (ev) {
        ev.preventDefault();
        if (menu && !menu.hidden) { tutup(false); return; }
        /* Hanya isian di panel tab yang sedang tampil. */
        var p = tombol.closest(".panel");
        var x = terakhir && (!p || p.contains(terakhir)) ? terakhir : null;
        buka(x, tombol);
      });
    });

    document.addEventListener("keydown", function (ev) {
      if (!ev.ctrlKey || !ev.shiftKey || ev.metaKey || ev.altKey) return;
      if ((ev.key || "").toLowerCase() !== "u") return;
      var x = document.activeElement;
      if (!bisaDiubah(x)) return;
      ev.preventDefault();
      if (menu && !menu.hidden) { tutup(true); return; }
      buka(x, null);
    });
  }

  /* ------------- SK kolektif dari daftar berkas ------------- */
  /* Centang berkas Hak Milik di satu desa, lalu "SK kolektif" membuka dialog
     data kegiatan (web._dialog_kolektif). Syaratnya diperiksa di sini supaya
     petugas langsung tahu, dan diperiksa lagi di server (sk_kolektif.periksa).
     Shift+klik mencentang satu rentang. Isian kegiatan diingat di peramban. */
  function pasangKolektif() {
    var form = document.querySelector("form[data-sk-kolektif]");
    if (!form) return;
    var tombol = [].slice.call(form.querySelectorAll("[data-kolektif-buka]"));
    var NAMA_HAK = { HM: "Hak Milik", HP: "Hak Pakai" };
    var info = form.querySelector("[data-kolektif-jumlah]");
    var semua = form.querySelector("[data-pilih-semua]");
    var awal = info.textContent, KUNCI = "sk-kolektif-isian", terakhir = null;

    function kotak() { return [].slice.call(form.querySelectorAll('input[name="id"]')); }
    function terpilih() { return kotak().filter(function (x) { return x.checked; }); }
    function dialogDari(jenis) {
      return form.querySelector('[data-kolektif-dialog="' + jenis + '"]');
    }
    /* Syarat kedua dokumen. Selebihnya (mis. panitia) diperiksa server. */
    function masalahUmum(c) {
      if (c.length < 2) return "centang minimal dua berkas";
      if (c.some(function (x) { return !NAMA_HAK[x.dataset.hak]; }))
        return "dokumen kolektif hanya untuk Hak Milik atau Hak Pakai";
      if (c.some(function (x) { return x.dataset.hak !== c[0].dataset.hak; }))
        return "jenis haknya harus sama";
      if (c.some(function (x) { return !x.dataset.desa; }))
        return "ada berkas yang letak tanahnya belum diisi";
      var desa = {};
      c.forEach(function (x) { desa[x.dataset.desa] = 1; });
      var n = Object.keys(desa).length;
      return n > 1 ? "berkasnya tersebar di " + n + " desa, harus satu desa" : "";
    }
    function masalah(jenis, c) {
      return masalahUmum(c) || (jenis === "sk" && c[0].dataset.hak !== "HM" ?
        "SK kolektif hanya untuk Hak Milik" : "");
    }
    /* Tombol turun lapang: jumlahnya hanya berkas yang benar-benar akan berubah.
       Yang sudah berfoto dilewati; server memeriksanya lagi (rute turun_lapang). */
    var aksiLapang = [].slice.call(form.querySelectorAll("[data-lapang-aksi]"));
    aksiLapang.forEach(function (b) { b.dataset.teks = b.textContent; });
    function segarkanLapang(c) {
      aksiLapang.forEach(function (b) {
        var siap = b.dataset.lapangAksi === "siap";
        var n = c.filter(function (x) {
          return x.dataset.ubah === "1" &&
            (siap ? x.dataset.lapang === "belum" : x.dataset.bertanda === "1");
        }).length;
        b.disabled = !n;
        b.textContent = b.dataset.teks + (n ? " (" + n + ")" : "");
        b.title = n || !c.length ? "" : siap
          ? "Yang dicentang sudah ditandai, sudah punya foto, atau hanya boleh diubah admin"
          : "Yang dicentang tidak ada yang bertanda siap";
      });
    }
    function segarkan() {
      var semuaKotak = kotak(), c = terpilih(), m = masalahUmum(c);
      var foto = c.filter(function (x) { return x.dataset.lapang === "sudah"; }).length;
      info.textContent = !c.length ? awal :
        c.length + " berkas dipilih" + (foto ? " (" + foto + " sudah turun lapang)" : "") +
        " · " + (m ? "Risalah/SK kolektif: " + m : c[0].dataset.desa);
      segarkanLapang(c);
      tombol.forEach(function (b) {
        var salah = masalah(b.dataset.kolektifBuka, c);
        b.disabled = !!salah;
        b.title = c.length ? salah : "";
      });
      semua.checked = c.length > 0 && c.length === semuaKotak.length;
      semua.indeterminate = c.length > 0 && c.length < semuaKotak.length;
      semuaKotak.forEach(function (x) { x.closest("tr").classList.toggle("terpilih", x.checked); });
    }

    form.addEventListener("click", function (ev) {
      var x = ev.target;
      if (!(x.matches && x.matches('input[name="id"]'))) return;
      var daftar = kotak();
      if (ev.shiftKey && terakhir && terakhir !== x) {
        var a = daftar.indexOf(terakhir), b = daftar.indexOf(x);
        daftar.slice(Math.min(a, b), Math.max(a, b) + 1)
          .forEach(function (y) { y.checked = x.checked; });
      }
      terakhir = x;
    });
    /* Enter di kotak centang bawaannya mengirim form lewat tombol pertama. */
    form.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" && ev.target.type === "checkbox") ev.preventDefault();
    });
    form.addEventListener("change", function (ev) {
      if (ev.target === semua) {
        kotak().forEach(function (x) { x.checked = semua.checked; });
      }
      if (ev.target === semua || ev.target.name === "id") segarkan();
    });

    var ingat = [].slice.call(form.querySelectorAll(".kolektif-dialog [data-ingat]"));
    function buka(jenis) {
      var dialog = dialogDari(jenis), simpan = {};
      try { simpan = JSON.parse(localStorage.getItem(KUNCI) || "{}"); } catch (e) {}
      ingat.forEach(function (x) { if (!x.value && simpan[x.name]) x.value = simpan[x.name]; });
      var tahun = form.querySelector('[name="tahun_kegiatan"]');
      if (!tahun.value) tahun.value = new Date().getFullYear();
      var c = terpilih();
      dialog.querySelector("[data-kolektif-ringkas]").textContent =
        c.length + " bidang " + NAMA_HAK[c[0].dataset.hak] + " · " + c[0].dataset.desa;
      dialog.showModal();
      dialog.querySelector("input").focus();
    }
    tombol.forEach(function (b) {
      b.addEventListener("click", function () { buka(b.dataset.kolektifBuka); });
    });
    [].forEach.call(form.querySelectorAll(".kolektif-dialog"), function (dialog) {
      dialog.querySelector("[data-kolektif-tutup]").addEventListener("click", function () {
        dialog.close();
      });
      /* Enter bawaan peramban menekan tombol kirim PERTAMA di form (SK), jadi
         tiap dialog menekan tombolnya sendiri. */
      dialog.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" || ev.target.tagName !== "INPUT") return;
        ev.preventDefault();
        dialog.querySelector('button[type="submit"]').click();
      });
    });
    form.addEventListener("submit", function () {
      var simpan = {};
      ingat.forEach(function (x) { simpan[x.name] = x.value; });
      try { localStorage.setItem(KUNCI, JSON.stringify(simpan)); } catch (e) {}
      /* Unduhannya tidak berpindah halaman, jadi dialognya ditutup sendiri. */
      setTimeout(function () {
        [].forEach.call(form.querySelectorAll(".kolektif-dialog[open]"),
                        function (d) { d.close(); });
      }, 0);
    });
    segarkan();
  }

  /* ------------- cocokkan dengan dokumen fisik (tab Dokumen) ------------- */
  /* Satu kotak cari (web.py _bilah_cek_dokumen) menyaring slot .baku di kartu
     Dokumen baku dan .baris di kartu Dokumen tambahan & alas hak sekaligus:
     yang cocok disorot, sisanya disembunyikan, jadi petugas yang memegang
     dokumen fisik tak perlu menggulir. Pencocokan per kata dan mengabaikan
     tanda baca, jadi "593/12/2020" menemukan "593 / 12 / 2020". Kotaknya tidak
     bernama: tidak ikut Simpan, tidak ikut Cari & ganti, dan ketikannya tidak
     dianggap perubahan berkas (pasangJagaUbah). */
  function pasangCekDokumen() {
    var bilah = document.querySelector("[data-cek-dok]");
    if (!bilah) return;
    var panel = bilah.closest(".panel") || document;
    var cari = bilah.querySelector("[data-cek-dok-cari]");
    var hasil = bilah.querySelector("[data-cek-dok-hasil]");
    var tambah = bilah.querySelector("[data-cek-dok-tambah]");
    var awal = hasil.innerHTML;
    var kartuBaku = panel.querySelector('[data-salin-kartu="baku"]');
    var kartuDok = panel.querySelector('[data-salin-kartu="dokumen"]');
    var cocok = [], kini = -1;

    function normal(s) {
      return (s || "").toLowerCase().replace(/[^0-9a-zÀ-ɏ]+/g, " ").trim();
    }
    function nilai(el) {
      return [].map.call(el.querySelectorAll("textarea,input:not([type=hidden]),select"),
        function (x) {
          return x.tagName === "SELECT" ? (x.selectedOptions[0] || {}).textContent || ""
                                        : x.value;
        }).join(" ");
    }
    function satuan() {
      var u = [];
      if (kartuBaku) kartuBaku.querySelectorAll(".baku,.badan > .baris").forEach(function (el) {
        var l = el.querySelector("label");
        var isi = [].some.call(el.querySelectorAll("textarea,input:not([type=hidden])"),
          function (x) { return x.value.trim() !== ""; });
        // Nama slot ikut dicari: "sppf" menemukan slotnya walau masih kosong.
        u.push({ el: el, baku: true, isi: isi,
                 teks: normal((l ? l.textContent : "") + " " + nilai(el)) });
      });
      var w = kartuDok && kartuDok.querySelector("[data-dinamis]");
      if (w) [].forEach.call(w.children, function (el) {
        if (!el.classList.contains("baris")) return;
        var t = el.querySelector("textarea");
        u.push({ el: el, baku: false, isi: !!(t && t.value.trim()), teks: normal(nilai(el)) });
      });
      return u;
    }
    function nihil(kartu, ada, q) {
      if (!kartu) return;
      var p = kartu.querySelector(".cek-dok-nihil");
      if (!p) {
        p = document.createElement("p");
        p.className = "petunjuk cek-dok-nihil";
        kartu.querySelector(".badan").prepend(p);
      }
      p.hidden = ada || !q;
      p.textContent = "Tidak ada yang cocok dengan “" + q + "” di kartu ini.";
    }
    function tandaiKini(i) {
      cocok.forEach(function (u) { u.el.classList.remove("cek-kini"); });
      kini = i;
      if (i < 0 || !cocok[i]) return;
      var el = cocok[i].el;
      el.classList.add("cek-kini");
      el.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    function saring() {
      var q = cari.value.trim(), kata = normal(q).split(" ").filter(Boolean);
      var u = satuan(), nBaku = 0, nDok = 0, kosong = 0;
      cocok = [];
      u.forEach(function (x) {
        var c = kata.length > 0 && kata.every(function (k) { return x.teks.indexOf(k) >= 0; });
        x.el.classList.toggle("cek-sembunyi", kata.length > 0 && !c);
        x.el.classList.toggle("cek-cocok", c);
        x.el.classList.remove("cek-kini");
        if (!c) return;
        cocok.push(x);
        if (!x.isi) kosong++;
        else if (x.baku) nBaku++;
        else nDok++;
      });
      kini = -1;
      nihil(kartuBaku, cocok.some(function (x) { return x.baku; }), q);
      nihil(kartuDok, cocok.some(function (x) { return !x.baku; }), q);
      bilah.classList.toggle("ada", nBaku + nDok > 0);
      bilah.classList.toggle("tidak-ada", kata.length > 0 && nBaku + nDok === 0);
      tambah.hidden = !kata.length || nBaku + nDok > 0 || !kartuDok;
      if (!kata.length) { hasil.innerHTML = awal; return; }
      var bagian = [];
      if (nBaku) bagian.push(nBaku + " di Dokumen baku");
      if (nDok) bagian.push(nDok + " di Dokumen tambahan & alas hak");
      if (kosong) bagian.push(kosong + " slot cocok tapi masih kosong");
      hasil.textContent = nBaku + nDok > 0
        ? "✓ Sudah tercatat: " + bagian.join(" · ") + ". Enter untuk melompat."
        : "✗ Belum tercatat" + (kosong ? " (" + bagian.join("") + ")" : "") +
          ". Periksa ejaan/nomornya, atau tambahkan sebagai dokumen tambahan.";
    }

    /* Ketikan di kotak ini bukan perubahan berkas. */
    ["input", "change"].forEach(function (jenis) {
      cari.addEventListener(jenis, function (ev) {
        ev.stopPropagation();
        if (jenis === "input") saring();
      });
    });
    cari.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") {
        ev.preventDefault();  // jangan mengirim formulir berkas
        if (cocok.length) tandaiKini((kini + (ev.shiftKey ? cocok.length - 1 : 1)) % cocok.length);
      } else if (ev.key === "Escape" && cari.value) {
        ev.preventDefault();
        cari.value = "";
        saring();
      }
    });
    tambah.addEventListener("click", function () {
      var tombol = document.querySelector('[data-tambah="dokumen"]');
      if (!tombol) return;
      tombol.click();
      var w = kartuDok.querySelector("[data-dinamis]");
      var t = w && w.lastElementChild && w.lastElementChild.querySelector("textarea");
      if (!t) return;
      t.value = cari.value.trim();
      t.dispatchEvent(new Event("input", { bubbles: true }));
      saring();
      t.focus();
      t.closest(".baris").scrollIntoView({ block: "center", behavior: "smooth" });
    });

    /* Menempel tepat di bawah bilah judul + tab yang juga lengket. */
    function aturAtas() {
      var atas = document.querySelector(".lengket-atas");
      if (atas) bilah.style.top = (atas.getBoundingClientRect().height +
        (parseFloat(getComputedStyle(atas).top) || 0)) + "px";
    }
    aturAtas();
    window.addEventListener("resize", aturAtas);
  }

  /* ------------- lihat foto di pop-up ------------- */
  /* Tautan [data-lihat-foto] menuju foto ukuran penuh. Klik biasa membukanya di
     dialog; Ctrl+klik dan klik tengah tetap membuka tab baru. Panah kiri/kanan
     dan geser jari berpindah ke foto lain di halaman yang sama. */
  function pasangLihatFoto() {
    if (!document.querySelector("[data-lihat-foto],[data-pilih-hp]") || !window.HTMLDialogElement) return;
    var d = document.createElement("dialog");
    d.className = "lihat-foto";
    d.setAttribute("aria-label", "Foto");
    d.innerHTML = '<div class="lihat-kepala"><span class="lihat-nomor"></span>' +
      '<a class="btn kecil" target="_blank" rel="noopener">Ukuran penuh</a>' +
      '<button type="button" class="btn kecil" data-tutup>Tutup</button></div>' +
      '<div class="lihat-isi"><button type="button" class="btn lihat-pindah" data-geser="-1" ' +
      'aria-label="Foto sebelumnya">&#8249;</button><img alt="">' +
      '<button type="button" class="btn lihat-pindah" data-geser="1" ' +
      'aria-label="Foto berikutnya">&#8250;</button></div><p class="lihat-ket" aria-live="polite"></p>';
    document.body.appendChild(d);
    var img = d.querySelector("img"), ket = d.querySelector(".lihat-ket");
    var daftar = [], kini = 0, awalX = null;

    function tampil(i) {
      kini = (i + daftar.length) % daftar.length;
      var a = daftar[kini];
      d.classList.add("memuat");
      img.src = a.href;
      ket.textContent = a.dataset.ket || "";
      d.querySelector(".lihat-nomor").textContent = (kini + 1) + " dari " + daftar.length;
      d.querySelector("a").href = a.href;
      d.querySelectorAll(".lihat-pindah").forEach(function (b) { b.hidden = daftar.length < 2; });
    }
    img.addEventListener("load", function () { d.classList.remove("memuat"); });
    img.addEventListener("error", function () {
      if (!d.open) return;
      d.classList.remove("memuat");
      ket.textContent = "Fotonya tidak bisa dimuat.";
    });
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest("[data-lihat-foto]");
      if (!a || ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      daftar = [].slice.call((a.closest("dialog") || document).querySelectorAll("[data-lihat-foto]"));
      d.showModal();
      tampil(daftar.indexOf(a));
    });
    d.addEventListener("click", function (ev) {
      var geser = ev.target.closest("[data-geser]");
      if (geser) tampil(kini + Number(geser.dataset.geser));
      else if (ev.target === d || ev.target.closest("[data-tutup]")) d.close();
    });
    d.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowLeft") tampil(kini - 1);
      else if (ev.key === "ArrowRight") tampil(kini + 1);
      else return;
      ev.preventDefault();
    });
    d.addEventListener("touchstart", function (ev) {
      awalX = ev.touches.length === 1 ? ev.touches[0].clientX : null;
    }, { passive: true });
    d.addEventListener("touchend", function (ev) {
      var jauh = awalX === null ? 0 : ev.changedTouches[0].clientX - awalX;
      awalX = null;
      if (Math.abs(jauh) > 60 && daftar.length > 1) tampil(kini + (jauh < 0 ? 1 : -1));
    });
    d.addEventListener("close", function () { img.removeAttribute("src"); });
  }

  /* ------------- pilih foto dari HP di formulir berkas ------------- */
  /* Isi pop-up dimuat dari /foto-hp/pilih (rute/foto_hp.py) setiap kali mencari
     atau menyaring. Centangnya diingat di sini, jadi tidak hilang saat berganti
     pencarian. "Tambahkan" menaruh medan foto_hp di formulir; fotonya dipasang
     server saat berkas disimpan. */
  function pasangPilihHp() {
    var buka = document.querySelector("[data-pilih-hp]");
    var wadah = document.querySelector("[data-hp-dipilih]");
    if (!buka || !wadah || !window.HTMLDialogElement) return;
    var d = document.createElement("dialog");
    d.className = "pilih-dialog";
    d.setAttribute("aria-label", "Pilih foto dari HP");
    d.innerHTML = '<div class="pilih-kepala"><h2>Pilih foto dari HP</h2>' +
      '<button type="button" class="btn kecil" data-tutup>Tutup</button></div>' +
      '<div class="pilih-isi"></div><div class="pilih-kaki"><span class="petunjuk" aria-live="polite"></span>' +
      '<button type="button" class="btn utama" data-tambahkan>Tambahkan</button></div>';
    document.body.appendChild(d);
    var isi = d.querySelector(".pilih-isi"), tambahkan = d.querySelector("[data-tambahkan]");
    var dipilih = {}, terpasang = {}, urut = 0;

    function daftar(x) {
      return Object.keys(x).sort(function (a, b) { return x[a].urut - x[b].urut; });
    }
    function segarkan() {
      var n = daftar(dipilih).length;
      d.querySelector(".pilih-kaki .petunjuk").textContent = n
        ? n + " foto dipilih. Foto dari berkas lain disalin; berkas asalnya tidak berubah."
        : "Centang foto yang ingin dilampirkan.";
      tambahkan.disabled = !n && !daftar(terpasang).length;
      tambahkan.textContent = n ? "Tambahkan " + n + " foto" : "Tambahkan";
    }
    var permintaan = 0;
    function muat(tanya) {
      var ini = ++permintaan;
      isi.classList.add("memuat");
      tanya.set("berkas", buka.dataset.pilihHp);
      fetch("/foto-hp/pilih?" + tanya.toString(), { credentials: "same-origin" })
        .then(function (r) {
          if (!r.ok || !r.headers.get("X-Potongan")) throw new Error(r.status);
          return r.text();
        })
        .then(function (teks) {
          if (ini !== permintaan) return;       // sudah ada pencarian yang lebih baru
          isi.innerHTML = teks;
          isi.scrollTop = 0;
          isi.querySelectorAll("[data-foto-hp]").forEach(function (c) {
            c.checked = !c.disabled && !!dipilih[c.dataset.fotoHp];
          });
        })
        .catch(function () {
          if (ini !== permintaan) return;
          isi.innerHTML = '<div class="pesan galat">Fotonya gagal dimuat. Cek koneksi, atau muat ulang ' +
            "halaman kalau sudah lama dibuka. Simpan dulu isian berkasnya.</div>";
        })
        .then(function () { if (ini === permintaan) isi.classList.remove("memuat"); });
    }
    function dariFormulir(form) {
      var t = new URLSearchParams();
      [].forEach.call(form.elements, function (el) { if (el.name && el.value) t.set(el.name, el.value); });
      return t;
    }
    function gambarPilihan() {
      wadah.textContent = "";
      var id = daftar(terpasang);
      id.forEach(function (x) {
        var fig = document.createElement("figure"), img = document.createElement("img");
        var cap = document.createElement("figcaption"), medan = document.createElement("input");
        var lepas = document.createElement("button");
        img.src = terpasang[x].kecil; img.alt = "";
        cap.textContent = cap.title = terpasang[x].ket;
        medan.type = "hidden"; medan.name = "foto_hp"; medan.value = x;
        lepas.type = "button"; lepas.className = "btn kecil bahaya"; lepas.textContent = "×";
        lepas.setAttribute("aria-label", "Batal menambahkan foto ini");
        lepas.addEventListener("click", function () { delete terpasang[x]; gambarPilihan(); });
        [img, cap, medan, lepas].forEach(function (el) { fig.appendChild(el); });
        wadah.appendChild(fig);
      });
      if (id.length) {
        var info = document.createElement("div");
        info.className = "petunjuk";
        info.style.flexBasis = "100%";
        info.textContent = id.length + " foto dari HP siap ditambahkan — tekan Simpan.";
        wadah.appendChild(info);
      }
      wadah.dispatchEvent(new Event("change", { bubbles: true }));   // berkasnya belum disimpan
    }

    buka.addEventListener("click", function () {
      dipilih = Object.assign({}, terpasang);
      segarkan();
      isi.innerHTML = '<div class="lipat-tunggu"><span class="putar"></span>Memuat…</div>';
      d.showModal();
      muat(new URLSearchParams());
    });
    isi.addEventListener("submit", function (ev) {
      ev.preventDefault();
      muat(dariFormulir(ev.target));
    });
    isi.addEventListener("change", function (ev) {
      var el = ev.target;
      if (el.tagName === "SELECT") {
        if (el.name === "kec" && el.form.elements.desa) el.form.elements.desa.value = "";
        muat(dariFormulir(el.form));
      } else if (el.dataset.fotoHp) {
        if (el.checked) dipilih[el.dataset.fotoHp] = { urut: ++urut, kecil: el.dataset.kecil, ket: el.dataset.ket };
        else delete dipilih[el.dataset.fotoHp];
        segarkan();
      }
    });
    isi.addEventListener("click", function (ev) {
      /* Halaman berikutnya dan "Hapus saringan" menuju /foto-hp; muat di sini saja. */
      var a = ev.target.closest("a");
      if (!a || a.pathname !== "/foto-hp") return;
      ev.preventDefault();
      muat(new URLSearchParams(a.search));
    });
    d.addEventListener("click", function (ev) {
      if (ev.target === d || ev.target.closest("[data-tutup]")) d.close();
    });
    tambahkan.addEventListener("click", function () {
      terpasang = dipilih;
      dipilih = {};
      gambarPilihan();
      d.close();
      wadah.scrollIntoView({ block: "center", behavior: "smooth" });
    });
  }

  /* ------------- centang banyak foto dari HP ------------- */
  function pasangPilihFoto() {
    var form = document.querySelector("form[data-pilih-foto]");
    if (!form) return;
    var centang = [].slice.call(form.querySelectorAll('input[name="foto"]'));
    var semua = form.querySelector("[data-pilih-semua]");
    if (!centang.length || !semua) return;
    var kotak = semua.querySelector("input"), jumlah = form.querySelector("[data-pilih-jumlah]");
    semua.hidden = false;
    function segarkan() {
      var n = centang.filter(function (c) { return c.checked; }).length;
      kotak.checked = n === centang.length;
      kotak.indeterminate = n > 0 && n < centang.length;
      jumlah.textContent = n ? n + " foto dipilih" : "Centang fotonya dulu";
      form.querySelectorAll('button[name="aksi"]').forEach(function (b) { b.disabled = !n; });
    }
    kotak.addEventListener("change", function () {
      centang.forEach(function (c) { c.checked = kotak.checked; });
      segarkan();
    });
    form.addEventListener("change", segarkan);
    /* Tombol Back memulihkan centangnya sesudah halaman digambar. */
    window.addEventListener("pageshow", segarkan);
    segarkan();
  }

  function pasangJagaUbah() {
    var form = document.querySelector("form[data-jaga-ubah]");
    if (!form) return;
    var ubah = false;
    var tandai = function () { ubah = true; };
    form.addEventListener("change", tandai);
    form.addEventListener("input", tandai);
    form.addEventListener("submit", function () { ubah = false; });
    window.addEventListener("beforeunload", function (ev) {
      if (!ubah) return;
      ev.preventDefault();
      ev.returnValue = "";
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    pasangMenu();
    pasangTab();
    pasangLangkah();
    pasangBarisDinamis();
    pindahDokumen.pasang();
    pasangWilayah();
    pasangNib();
    pasangLuas();
    pasangSaring();
    pasangSaringanServer();
    pasangSimpanPintas();
    pasangKonfirmasi();
    pasangLipat();
    pasangSaringLipat();
    pasangPratinjauFoto();
    pasangRincianBaku();
    pasangCetak();
    pasangPeriksa();
    pasangSurat();
    pasangSusun();
    pasangSinkron();
    pasangSalin();
    pasangGanti();
    pasangUbahHuruf();
    pasangOcr();
    pasangRedaksi();
    pasangUnggah();
    pasangBacaKtp();
    pasangKolektif();
    pasangCekDokumen();
    pasangLihatFoto();
    pasangPilihFoto();
    pasangPilihHp();
    pasangJagaUbah();
  });
})();
