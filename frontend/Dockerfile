# Gradi se iz korena repozitorija: docker build -f frontend/Dockerfile .
FROM nginx:alpine

# URL zaledja (Flask) in vrata; nginx ob zagonu vstavi vrednosti v predlogo #
ENV BACKEND_URL=http://backend:5000 \
    PORT=80

COPY frontend/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY frontend/style.css /usr/share/nginx/html/style.css
COPY frontend/img/ /usr/share/nginx/html/img/

EXPOSE 80
